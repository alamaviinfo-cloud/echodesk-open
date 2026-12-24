"""The usage records and the monthly caps.

`reserve` books the most a call can cost before the call is made; `settle` replaces that with the real cost. Spending
is therefore one sum over the month's rows, calls in progress included. When the real cost is unknown (a timeout, a
killed worker) the reservation stays: the caps count too much rather than too little.
"""

from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.vision.errors import ModelNotPriced, MonthlyCapReached, ServerCapReached
from apps.vision.models import VisionBudgetLock, VisionUsage
from config import settings

Status = VisionUsage.Status
_MTOK = Decimal(1_000_000)


def price(input_tokens: int, output_tokens: int) -> Decimal:
    prices = settings.ai.prices
    if prices is None:
        raise ModelNotPriced()
    return (prices[0] * input_tokens + prices[1] * output_tokens) / _MTOK


def month_spend(charity_id=None) -> Decimal:
    """This month's spending, calls in progress included: one organization's, or everybody's."""
    start = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    rows = VisionUsage.objects.filter(created_at__gte=start)
    if charity_id is not None:
        rows = rows.filter(charity_id=charity_id)
    return rows.aggregate(total=Sum("cost_usd"))["total"] or Decimal("0")


def ensure_room(charity_id) -> None:
    """Refuse early, before anything is prepared, when a cap is already used up. `reserve` decides for each call."""
    if month_spend(charity_id) >= settings.ai.monthly_cap_usd:
        raise MonthlyCapReached()
    if month_spend() >= settings.ai.server_monthly_cap_usd:
        raise ServerCapReached()


def reserve(call_id, *, charity_id, feature: str, amount: Decimal) -> None:
    """Book `amount` for a call about to be made, or refuse it. Durable: the row must be committed before the call,
    or a call running next to it would not see the reservation."""
    with transaction.atomic(durable=True):
        VisionBudgetLock.objects.get_or_create(pk=1)
        VisionBudgetLock.objects.select_for_update().get(pk=1)
        if month_spend(charity_id) + amount > settings.ai.monthly_cap_usd:
            raise MonthlyCapReached()
        if month_spend() + amount > settings.ai.server_monthly_cap_usd:
            raise ServerCapReached()
        VisionUsage.objects.create(
            id=call_id, charity_id=charity_id, feature=feature, model=settings.ai.model, cost_usd=amount
        )


def settle(call_id, status: str, *, tokens: tuple[int, int] | None = None, unbilled: bool = False) -> None:
    """End a call: `tokens` (input, output) as the provider reported them, or `unbilled` when it turned the request
    away. With neither, the reservation stays as the cost."""
    changes = {"status": status, "finished_at": timezone.now()}
    if tokens is not None:
        changes |= {
            "input_tokens": tokens[0],
            "output_tokens": tokens[1],
            "cost_usd": price(*tokens),
            "cost_estimated": False,
        }
    elif unbilled:
        changes |= {"cost_usd": Decimal("0"), "cost_estimated": False}
    # An interrupted call too: its answer may still arrive, and then its real cost is known after all.
    VisionUsage.objects.filter(pk=call_id, status__in=(Status.RUNNING, Status.INTERRUPTED)).update(**changes)


def interrupt(call_id) -> None:
    """The worker that made this call is gone. What the call cost is unknown, so the reservation stays."""
    VisionUsage.objects.filter(pk=call_id, status=Status.RUNNING).update(
        status=Status.INTERRUPTED, finished_at=timezone.now()
    )


def find(call_id) -> VisionUsage | None:
    """The record of a call; None means that nothing was sent."""
    return VisionUsage.objects.filter(pk=call_id).first() if call_id is not None else None
