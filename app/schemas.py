from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal["initiator", "manager", "finance", "procurement", "system"]
Status = Literal[
    "DRAFT", "ON_REVIEW", "CHECKING", "APPROVED", "COMPLETED", "REJECTED", "EXPIRED"
]
Product = Annotated[str, Field(min_length=1, max_length=255)]
Quantity = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
Price = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
Budget = Annotated[Decimal, Field(ge=0, max_digits=22, decimal_places=2)]


class Input(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, from_attributes=True
    )


class Create(Input):
    product_name: Product
    quantity: Quantity
    unit_price: Price
    budget: Budget


class Action(Input):
    comment: str | None = None
    product_name: Product | None = None
    quantity: Quantity | None = None
    unit_price: Price | None = None
    budget: Budget | None = None
    purchase_result: Literal["PASS", "FAIL"] | None = None

    @model_validator(mode="after")
    def check_fields(self):
        if any(getattr(self, k) is None for k in self.model_fields_set - {"comment"}):
            raise ValueError("Поле заявки не может быть null")
        return self


class Item(Create):
    id: UUID
    number: str
    status: Status
    total_amount: Decimal
    finance_result: str
    purchase_result: str
    created_at: datetime
    updated_at: datetime


class Page(BaseModel):
    total: int
    items: list[Item]


class Event(BaseModel):
    id: int
    purchase_request_id: UUID
    action: str
    from_status: Status | None
    to_status: Status
    actor_role: Role
    actor: str
    comment: str | None
    occurred_at: datetime


class Error(BaseModel):
    error: str
    detail: str


class Health(BaseModel):
    status: str
    db: str
