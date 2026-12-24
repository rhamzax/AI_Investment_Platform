from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from market.base import InvalidTickerError, check_ticker


class OrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    client_id: UUID
    ticker: str
    side: Literal["buy", "sell"]
    type: Literal["market", "limit"]
    shares: Decimal | None = Field(None, gt=0, max_digits=12, decimal_places=4)
    dollars: Decimal | None = Field(None, gt=0, max_digits=12, decimal_places=2)
    limit_price: Decimal | None = Field(None, gt=0, max_digits=12, decimal_places=4)

    @field_validator("ticker")
    @classmethod
    def _ticker(cls, v: str) -> str:
        try:
            return check_ticker(v.strip().upper())
        except InvalidTickerError as e:
            raise ValueError(str(e)) from None

    @model_validator(mode="after")
    def _shape(self):
        if (self.shares is None) == (self.dollars is None):
            raise ValueError("Give either shares or dollars, not both and not neither.")
        if self.type == "limit" and self.limit_price is None:
            raise ValueError("A limit order needs a limit price.")
        if self.type == "market" and self.limit_price is not None:
            raise ValueError("A market order has no limit price.")
        return self
