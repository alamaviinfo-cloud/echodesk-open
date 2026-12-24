from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

# USD per million tokens (input, output), as listed by Anthropic in December 2026. Check them against your own bill.
KNOWN_PRICES: dict[str, tuple[Decimal, Decimal]] = {
    "claude-opus-5-5": (Decimal("4"), Decimal("20")),
    "claude-opus-5-6": (Decimal("4"), Decimal("20")),
    "claude-sonnet-5-6": (Decimal("2"), Decimal("10")),
}


class AISettings(BaseModel):
    """The one AI use of the product: reading photographed paper forms with Claude (`AI__…` in the environment).

    Without `AI__API_KEY` it is off. The key is read from the environment only: it is never stored in the database and
    never logged. A plain model, not a `BaseSettings`: on its own that would also read variables without the `AI__`
    prefix, and an unrelated `API_KEY` on the server would switch the AI on.
    """

    model_config = ConfigDict(hide_input_in_errors=True)

    api_key: SecretStr = SecretStr("")
    # How long the provider keeps what it receives depends on the model and on your contract with the provider.
    # The model must read images up to 2576 px (Claude 4.7 or later) and support structured outputs.
    model: str = "claude-opus-5-5"
    # Prices of `model` in USD per million tokens. Needed, both of them, for a model that is not in `KNOWN_PRICES`:
    # without a price the caps below cannot be counted, so nothing is sent.
    price_input_per_mtok: Decimal | None = Field(None, gt=0)
    price_output_per_mtok: Decimal | None = Field(None, gt=0)
    # Spending limits per calendar month. 0 allows nothing.
    monthly_cap_usd: Decimal = Field(Decimal("20"), ge=0)  # each organization
    server_monthly_cap_usd: Decimal = Field(Decimal("100"), ge=0)  # all organizations together
    timeout_seconds: float = Field(300, gt=0)

    @field_validator("price_input_per_mtok", "price_output_per_mtok", mode="before")
    @classmethod
    def _blank_is_unset(cls, value):
        return None if isinstance(value, str) and not value.strip() else value

    @property
    def enabled(self) -> bool:
        return bool(self.api_key.get_secret_value().strip())

    @property
    def prices(self) -> tuple[Decimal, Decimal] | None:
        """(input, output) in USD per million tokens; None when the model's price is not known."""
        given = (self.price_input_per_mtok, self.price_output_per_mtok)
        if given == (None, None):
            return KNOWN_PRICES.get(self.model)
        return None if None in given else given
