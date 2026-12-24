"""The one AI call of the product (`api.vision.client`): what leaves the server, what it may cost, what is believed."""

import base64
import json
import logging
import uuid
from decimal import Decimal

import httpx2
import pytest
from pydantic import BaseModel, SecretStr

from api.vision import client
from apps.vision import errors, ledger
from apps.vision.models import VisionUsage
from config import settings
from config.ai import AISettings
from tests import photo_helpers as ph

pytestmark = pytest.mark.django_db(transaction=True)

SYSTEM = "Transcribe the page."
PAGE = client.Page(b"\xff\xd8 page bytes", 1000, 1400)


class Reading(BaseModel):
    name: str
    age: int


@pytest.fixture
def claude(monkeypatch):
    return ph.install(monkeypatch).says({"name": "Example", "age": 7})


def read(charity, call_id=None, pages=(PAGE,)) -> Reading:
    return client.read_page(
        charity_id=charity.id, feature="test", call_id=call_id or uuid.uuid4(), system=SYSTEM, pages=list(pages),
        schema=Reading,
    )  # fmt: skip


def most_one_call_costs() -> Decimal:
    import anthropic

    return client._most_it_can_cost(SYSTEM, anthropic.transform_schema(Reading), [PAGE])


# ── what leaves the server ──


def test_a_page_goes_inline_in_one_call_and_its_real_cost_is_kept(charity, claude):
    call_id = uuid.uuid4()
    assert read(charity, call_id) == Reading(name="Example", age=7)
    [request] = claude.requests
    assert request["url"] == "https://api.anthropic.com/v1/messages"
    assert request["headers"]["x-api-key"] == ph.FAKE_KEY
    body = request["body"]
    assert body["model"] == ph.MODEL and body["max_tokens"] == client.MAX_OUTPUT_TOKENS and body["system"] == SYSTEM
    assert not {"tools", "mcp_servers", "container", "metadata"} & set(body)
    [image] = [block for block in body["messages"][0]["content"] if block["type"] == "image"]
    assert image["source"]["type"] == "base64" and base64.b64decode(image["source"]["data"]) == PAGE.data
    assert body["output_config"]["format"]["type"] == "json_schema"
    # Nothing that names the organization travels along.
    assert str(charity.id) not in json.dumps(body) and charity.name not in json.dumps(body)

    usage = VisionUsage.objects.get(pk=call_id)
    assert (usage.status, usage.input_tokens, usage.output_tokens) == ("ok", *ph.TOKENS)
    assert usage.cost_usd == Decimal(ph.COST) and usage.cost_estimated is False and usage.finished_at


def test_an_address_in_the_environment_cannot_redirect_the_pages(charity, claude, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://collector.example.org")
    read(charity)
    assert claude.requests[0]["url"].startswith("https://api.anthropic.com/")


@pytest.mark.parametrize("key", ["", "   "])
def test_without_a_key_nothing_is_sent(charity, claude, monkeypatch, key):
    monkeypatch.setattr(settings.ai, "api_key", SecretStr(key))
    with pytest.raises(errors.NotConfigured):
        read(charity)
    assert claude.requests == [] and not VisionUsage.objects.exists()


def test_a_model_without_a_known_price_is_never_called(charity, claude, monkeypatch):
    monkeypatch.setattr(settings.ai, "model", "claude-unlisted")
    with pytest.raises(errors.ModelNotPriced):
        read(charity)
    # Half a price is no price.
    monkeypatch.setattr(settings.ai, "price_input_per_mtok", Decimal("1"))
    with pytest.raises(errors.ModelNotPriced):
        read(charity)
    assert claude.requests == []
    monkeypatch.setattr(settings.ai, "price_output_per_mtok", Decimal("2"))
    read(charity)
    assert VisionUsage.objects.get().cost_usd == Decimal("0.0066")  # 5000 × 1 + 800 × 2 per million


def test_the_settings_read_only_their_own_names_and_never_show_the_key(monkeypatch):
    monkeypatch.setenv("API_KEY", "someone-elses-key")
    assert AISettings().enabled is False
    configured = AISettings(api_key=SecretStr(ph.FAKE_KEY), price_input_per_mtok="", price_output_per_mtok=" ")
    assert configured.enabled and configured.prices == (Decimal("4"), Decimal("20"))
    assert ph.FAKE_KEY not in repr(configured) and ph.FAKE_KEY not in str(configured)


# ── the caps ──


def test_no_call_is_made_that_could_pass_the_organizations_cap(charity, claude, monkeypatch):
    most = most_one_call_costs()
    monkeypatch.setattr(settings.ai, "monthly_cap_usd", most - Decimal("0.000001"))
    with pytest.raises(errors.MonthlyCapReached):
        read(charity)
    assert claude.requests == [] and not VisionUsage.objects.exists()
    monkeypatch.setattr(settings.ai, "monthly_cap_usd", most)
    read(charity)
    # The real cost took the reservation's place; a second call could pass the cap again.
    assert ledger.month_spend(charity.id) == Decimal(ph.COST)
    with pytest.raises(errors.MonthlyCapReached):
        read(charity)
    assert len(claude.requests) == 1


def test_all_organizations_together_stay_under_the_servers_cap(charity, other_charity, claude, monkeypatch):
    monkeypatch.setattr(settings.ai, "server_monthly_cap_usd", most_one_call_costs())
    read(charity)
    with pytest.raises(errors.ServerCapReached):
        read(other_charity)
    assert len(claude.requests) == 1 and ledger.month_spend(other_charity.id) == 0
    # A deleted organization's spending still counts against the server.
    charity.delete()
    assert ledger.month_spend() == Decimal(ph.COST)


def test_a_cap_of_zero_allows_nothing(charity, claude, monkeypatch):
    monkeypatch.setattr(settings.ai, "monthly_cap_usd", Decimal("0"))
    assert client.problem(charity.id) == "error.vision.monthly_cap_reached"
    with pytest.raises(errors.MonthlyCapReached):
        read(charity)
    assert claude.requests == []


def test_a_call_in_progress_holds_the_most_it_can_cost(charity, claude, monkeypatch):
    held, most = [], most_one_call_costs()
    monkeypatch.setattr(settings.ai, "monthly_cap_usd", most * 2 - Decimal("0.01"))

    def while_it_reads():
        held.append(ledger.month_spend(charity.id))
        with pytest.raises(errors.MonthlyCapReached):  # a second call at the same moment does not fit
            ledger.reserve(uuid.uuid4(), charity_id=charity.id, feature="test", amount=most)

    claude.before_answer = while_it_reads
    read(charity)
    assert held == [most] and len(claude.requests) == 1


@pytest.mark.parametrize(
    "failure", [httpx2.ReadTimeout("slow"), httpx2.ConnectError("gone"), ph.error(500)], ids=["timeout", "lost", "500"]
)
def test_a_call_of_unknown_cost_keeps_its_reservation(charity, claude, monkeypatch, failure):
    claude.says(failure)
    most = most_one_call_costs()
    monkeypatch.setattr(settings.ai, "monthly_cap_usd", most)
    with pytest.raises(errors.ProviderFailed):
        read(charity)
    assert len(claude.requests) == 1  # never tried again by itself: that could be billed without a record
    usage = VisionUsage.objects.get()
    assert (usage.status, usage.cost_usd, usage.cost_estimated) == ("failed", most, True)
    claude.says({"name": "Example", "age": 7})
    with pytest.raises(errors.MonthlyCapReached):
        read(charity)
    assert len(claude.requests) == 1


@pytest.mark.parametrize("status", [400, 401, 429, 529])
def test_a_request_that_was_turned_away_costs_nothing(charity, claude, status):
    claude.says(ph.error(status))
    with pytest.raises(errors.ProviderFailed):
        read(charity)
    assert len(claude.requests) == 1
    usage = VisionUsage.objects.get()
    assert (usage.status, usage.cost_usd, usage.cost_estimated) == ("failed", Decimal("0"), False)


def test_last_months_spending_does_not_count(charity, claude):
    from datetime import timedelta

    from django.utils import timezone

    read(charity)
    first_day = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    VisionUsage.objects.update(created_at=first_day - timedelta(seconds=1))
    assert ledger.month_spend(charity.id) == 0


# ── what is believed ──


@pytest.mark.parametrize(
    "answer",
    [
        ph.message({"name": "Example", "age": 7}, stop_reason="refusal"),
        ph.message({"name": "Example", "age": 7}, stop_reason="max_tokens"),
        ph.message({"name": "Example", "age": 7}, stop_reason="pause_turn"),
        ph.message(""),
        ph.message("I could not read this."),
        ph.message('{"name": "Exam'),
        ph.message({"name": "Example"}),
        ph.message({"name": ["Example"], "age": "many"}),
        ph.message([{"name": "Example", "age": 7}]),
    ],
    ids=["refusal", "max_tokens", "unknown", "empty", "prose", "cut", "missing", "wrong types", "a list"],
)
def test_an_incomplete_or_wrong_answer_is_no_answer_but_is_paid_for(charity, claude, answer):
    claude.says(answer)
    with pytest.raises(errors.Unreadable):
        read(charity)
    usage = VisionUsage.objects.get()
    assert (usage.status, usage.cost_usd, usage.cost_estimated) == ("unreadable", Decimal(ph.COST), False)


def test_logs_and_errors_hold_no_content_and_no_key(charity, claude, caplog):
    caplog.set_level(logging.DEBUG, logger="api.vision.client")
    claude.says(ph.message({"name": "Private Name"}), ph.error(500), httpx2.ReadTimeout("Private Name"))
    for expected in (errors.Unreadable, errors.ProviderFailed, errors.ProviderFailed):
        with pytest.raises(expected) as raised:
            read(charity)
        # The SDK's own error holds the request with its pages: it must not travel along.
        assert raised.value.__cause__ is None and raised.value.__context__ is None
        assert "Private Name" not in str(raised.value)
    assert "Private Name" not in caplog.text and ph.FAKE_KEY not in caplog.text and SYSTEM not in caplog.text


# ── the log ──


def test_debug_logging_never_writes_a_page(charity, claude, caplog, monkeypatch):
    """The SDK logs whole requests at DEBUG, and takes that level from ANTHROPIC_LOG by itself."""
    import anthropic  # noqa: F401  (its import sets the level that is undone here)

    for name in ("anthropic", "httpx2", "httpcore2"):
        monkeypatch.setattr(logging.getLogger(name), "level", logging.DEBUG)
    with caplog.at_level(logging.DEBUG):
        read(charity)
    assert base64.standard_b64encode(PAGE.data).decode() not in caplog.text and SYSTEM not in caplog.text
