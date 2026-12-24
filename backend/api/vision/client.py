"""The only place that talks to the AI model: page images in, a checked answer out.

- The Claude API through the official SDK. The address is fixed here, so an `ANTHROPIC_BASE_URL` in the environment
  cannot send the pages somewhere else.
- The most the call can cost is reserved against the monthly caps before it is made (`apps.vision.ledger`). The SDK's
  own retries are off: a second try after a timeout could be billed without a record. A person starts the next try.
- No tools, no stored files, no batches: the pages go inline and the answer comes back in the same call.
- The answer must be complete and match the schema. A refusal, an answer cut short or a wrong shape is `Unreadable`,
  and none of it reaches the caller.
- Nothing is logged but the kind of failure, the status and the provider's request id.
"""

import base64
import json
import logging
import math
from dataclasses import dataclass
from decimal import Decimal

from pydantic import BaseModel, ValidationError

from api.asgi_context import close_connections_sync
from apps.vision import ledger
from apps.vision.errors import ModelNotPriced, NotConfigured, ProviderFailed, Unreadable, VisionError
from config import settings

logger = logging.getLogger(__name__)

BASE_URL = "https://api.anthropic.com"
# The model's thinking counts against it too.
MAX_OUTPUT_TOKENS = 16_000
EFFORT = "medium"
# An image costs one token per tile of 28 × 28 px.
TILE = 28
# Input the provider adds around ours, counted generously in the reservation.
OVERHEAD_TOKENS = 2_000
OVERLOADED = 529


@dataclass(frozen=True)
class Page:
    data: bytes  # JPEG
    width: int
    height: int


def ensure_ready(charity_id) -> None:
    """Raise the reason why no page of this organization can be read now."""
    if not settings.ai.enabled:
        raise NotConfigured()
    if settings.ai.prices is None:
        raise ModelNotPriced()
    ledger.ensure_room(charity_id)


def problem(charity_id) -> str | None:
    """The same as a code, for a status screen."""
    try:
        ensure_ready(charity_id)
    except VisionError as refused:
        return refused.code
    return None


def _content(pages: list[Page]) -> list[dict]:
    sizes = "; ".join(f"page {n}: {p.width}×{p.height} px" for n, p in enumerate(pages, start=1))
    content: list[dict] = [{"type": "text", "text": f"{len(pages)} page(s). Sizes: {sizes}."}]
    for number, page in enumerate(pages, start=1):
        content.append({"type": "text", "text": f"Page {number}:"})
        content.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": base64.standard_b64encode(page.data).decode("ascii"),
            },
            # Positions come back in pixels of the image the model saw. If it had to shrink the page they would point
            # to the wrong place, so such a page is refused instead.
            "transformations": {"oversized_image": "error"},
        })  # fmt: skip
    return content


def _most_it_can_cost(system: str, schema: dict, pages: list[Page]) -> Decimal:
    """An upper bound: a text has at most as many tokens as bytes, and the output is capped."""
    text = len(system.encode()) + len(json.dumps(schema).encode()) + 100 * (len(pages) + 1)
    tiles = sum(math.ceil(p.width / TILE) * math.ceil(p.height / TILE) for p in pages)
    return ledger.price(text + tiles + OVERHEAD_TOKENS, MAX_OUTPUT_TOKENS)


def _client():
    import anthropic  # about a second of imports, only paid by the process that reads

    # The SDK takes its log level from ANTHROPIC_LOG when it is imported, and at DEBUG it logs the pages themselves.
    for name in ("anthropic", "httpx2", "httpcore2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    return anthropic.Anthropic(
        api_key=settings.ai.api_key.get_secret_value().strip(),
        base_url=BASE_URL,
        timeout=settings.ai.timeout_seconds,
        max_retries=0,
    )


def _send(call_id, system: str, schema: dict, pages: list[Page]):
    import anthropic

    try:
        with _client() as client:
            return client.messages.create(
                model=settings.ai.model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                messages=[{"role": "user", "content": _content(pages)}],
                output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}},
            )
    except anthropic.APIStatusError as refused:
        # A request that was turned away costs nothing; after a server error nobody knows.
        turned_away = refused.status_code < 500 or refused.status_code == OVERLOADED
        ledger.settle(call_id, ledger.Status.FAILED, unbilled=turned_away)
        logger.warning("reading pages failed: status %s, request %s", refused.status_code, refused.request_id)
    except Exception as failed:  # timeout, lost connection, an answer the SDK cannot read
        ledger.settle(call_id, ledger.Status.FAILED)
        logger.warning("reading pages failed: %s", type(failed).__name__)
    # Outside the handlers: the SDK's error holds the request and must not travel along as this one's context.
    raise ProviderFailed()


def _tokens(message) -> tuple[int, int] | None:
    """Input and output tokens; None when nothing was reported. We ask for no prompt cache; should the provider report
    cached tokens anyway, they count as plain input."""
    usage = message.usage
    read = usage.input_tokens + (usage.cache_creation_input_tokens or 0) + (usage.cache_read_input_tokens or 0)
    return (read, usage.output_tokens) if read or usage.output_tokens else None


def _parsed[Answer: BaseModel](message, schema: type[Answer]) -> Answer | None:
    """The answer, or None. Every stop reason but `end_turn` (refusal, `max_tokens`, a schema that was not met, or one
    added later) means the answer is not whole."""
    if message.stop_reason != "end_turn":
        logger.info("reading pages gave no answer: %s, request %s", message.stop_reason, message._request_id)
        return None
    texts = [block.text for block in message.content if block.type == "text"]
    try:
        return schema.model_validate_json(texts[-1]) if texts else None
    except ValidationError:  # not logged: the error quotes the values that were read
        return None


def read_page[Answer: BaseModel](
    *, charity_id, feature: str, call_id, system: str, pages: list[Page], schema: type[Answer]
) -> Answer:
    """Read the pages of one paper in one call and answer `schema`. Raises a `VisionError`, never a partial answer.

    `call_id` is a new UUID; the call's usage record gets it. `system` must hold nothing from the database. Call it
    outside a transaction, with no row locked: it can take minutes."""
    import anthropic

    ensure_ready(charity_id)
    json_schema = anthropic.transform_schema(schema)
    ledger.reserve(
        call_id, charity_id=charity_id, feature=feature, amount=_most_it_can_cost(system, json_schema, pages)
    )
    close_connections_sync()  # not held while the model reads
    message = _send(call_id, system, json_schema, pages)
    answer = _parsed(message, schema)
    status = ledger.Status.UNREADABLE if answer is None else ledger.Status.OK
    ledger.settle(call_id, status, tokens=_tokens(message))
    if answer is None:
        raise Unreadable()
    return answer
