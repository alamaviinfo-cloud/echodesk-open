from django.db.models import Q
from fastapi import HTTPException

from apps.currencies.models import Currency


async def list_system_currencies() -> list[Currency]:
    return [c async for c in Currency.objects.filter(is_active=True, charity__isnull=True)]


def charity_scope(charity) -> Q:
    """The currencies an organization may use: the shared ones and its own."""
    return Q(charity__isnull=True) | Q(charity=charity)


async def resolve_currency_for_charity(code: str, charity) -> Currency | None:
    """The one lookup by code, so another organization's own currency is never picked.

    An organization cannot create a code the shared list has, so at most one row matches.
    """
    return await Currency.objects.filter(charity_scope(charity), code=code.upper(), is_active=True).afirst()


async def list_catalog(charity) -> list[Currency]:
    return [c async for c in Currency.objects.filter(charity_scope(charity), is_active=True)]


async def create_custom_currency(charity, data: dict) -> Currency:
    code = data["code"].upper()

    if await Currency.objects.filter(charity__isnull=True, code=code).aexists():
        raise HTTPException(status_code=400, detail="error.currency.code_reserved")
    if await Currency.objects.filter(charity=charity, code=code).aexists():
        raise HTTPException(status_code=400, detail="error.currency.code_exists")

    return await Currency.objects.acreate(
        charity=charity,
        code=code,
        name=data["name"],
        symbol=data["symbol"],
        decimal_places=data["decimal_places"],
    )


async def _own_currency(charity, code: str) -> Currency:
    currency = await Currency.objects.filter(charity=charity, code=code.upper()).afirst()
    if not currency:
        raise HTTPException(status_code=404, detail="error.currency.not_found")
    return currency


async def update_custom_currency(charity, code: str, data: dict) -> Currency:
    currency = await _own_currency(charity, code)
    fields = []
    for field in ("name", "symbol", "decimal_places"):
        if data.get(field) is not None:
            setattr(currency, field, data[field])
            fields.append(field)
    if fields:
        await currency.asave(update_fields=fields)
    return currency


async def delete_custom_currency(charity, code: str):
    currency = await _own_currency(charity, code)
    if charity.base_currency_id == currency.id:
        raise HTTPException(status_code=400, detail="error.currency.cannot_remove_base")
    # Deleting it would blank the currency of a recorded amount.
    if await _currency_in_use(currency):
        raise HTTPException(status_code=400, detail="error.currency.in_use")
    await currency.adelete()


async def _currency_in_use(currency: Currency) -> bool:
    from apps.beneficiaries.models import Distribution

    return await Distribution.objects.filter(currency=currency).aexists()


async def set_base_currency(charity, currency_code: str) -> Currency:
    currency = await resolve_currency_for_charity(currency_code, charity)
    if not currency:
        raise HTTPException(status_code=400, detail="error.currency.not_found")
    charity.base_currency = currency
    await charity.asave(update_fields=["base_currency"])
    return currency
