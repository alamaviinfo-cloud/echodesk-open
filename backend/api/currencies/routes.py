from fastapi import APIRouter, Depends

from api.dependencies import get_charity_from_path, get_current_user, require_permission

from . import services
from .schemas import BaseCurrencyOut, CurrencyOut, CustomCurrencyCreate, CustomCurrencyPatch, SetBaseCurrency

router = APIRouter(tags=["currencies"])


@router.get("/currencies", response_model=list[CurrencyOut])
async def list_currencies(user=Depends(get_current_user)):
    return await services.list_system_currencies()


@router.get(
    "/charities/{charity_id}/currencies/catalog",
    response_model=list[CurrencyOut],
    dependencies=[Depends(require_permission("charity.view"))],
)
async def list_catalog(charity=Depends(get_charity_from_path)):
    return await services.list_catalog(charity)


@router.post(
    "/charities/{charity_id}/currencies/custom",
    response_model=CurrencyOut,
    status_code=201,
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def create_custom_currency(data: CustomCurrencyCreate, charity=Depends(get_charity_from_path)):
    return await services.create_custom_currency(charity, data.model_dump())


@router.patch(
    "/charities/{charity_id}/currencies/custom/{currency_code}",
    response_model=CurrencyOut,
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def update_custom_currency(
    currency_code: str,
    data: CustomCurrencyPatch,
    charity=Depends(get_charity_from_path),
):
    return await services.update_custom_currency(charity, currency_code, data.model_dump())


@router.delete(
    "/charities/{charity_id}/currencies/custom/{currency_code}",
    status_code=204,
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def delete_custom_currency(currency_code: str, charity=Depends(get_charity_from_path)):
    await services.delete_custom_currency(charity, currency_code)


@router.put(
    "/charities/{charity_id}/currencies/base",
    response_model=BaseCurrencyOut,
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def set_base_currency(data: SetBaseCurrency, charity=Depends(get_charity_from_path)):
    currency = await services.set_base_currency(charity, data.currency_code)
    return BaseCurrencyOut(base_currency=currency.code)
