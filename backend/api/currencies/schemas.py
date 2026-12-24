from uuid import UUID

from pydantic import BaseModel, Field


class CurrencyOut(BaseModel):
    id: UUID
    code: str
    name: str
    symbol: str
    decimal_places: int
    is_custom: bool = False

    model_config = {"from_attributes": True}


class CustomCurrencyCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=5, pattern=r"^[A-Za-z0-9]+$")
    name: str = Field(..., min_length=1, max_length=100)
    symbol: str = Field(..., min_length=1, max_length=5)
    decimal_places: int = Field(2, ge=0, le=4)


class CustomCurrencyPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    symbol: str | None = Field(None, min_length=1, max_length=5)
    decimal_places: int | None = Field(None, ge=0, le=4)


class SetBaseCurrency(BaseModel):
    currency_code: str = Field(..., min_length=2, max_length=5)


class BaseCurrencyOut(BaseModel):
    base_currency: str
