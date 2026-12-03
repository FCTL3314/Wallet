from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, PositiveInt, StringConstraints, field_validator

BudgetAmount = Annotated[Decimal, Field(ge=0, decimal_places=8, max_digits=28)]


class AssignExpenseTag(BaseModel):
    category_ids: set[PositiveInt] = Field(min_length=1)
    tag: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ExpenseCategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    budgeted_amount: BudgetAmount = Decimal("0")
    currency_code: str | None = Field(default=None, max_length=10)
    tags: list[str] = []


class ExpenseCategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    budgeted_amount: BudgetAmount | None = None
    tags: list[str] | None = None
    currency_code: str | None = Field(default=None, max_length=10)

    @field_validator("name", "budgeted_amount", "tags", "currency_code")
    @classmethod
    def require_value(cls, value):
        if value is None:
            raise ValueError("Provide a value for this field")
        return value


class ExpenseCategoryResponse(BaseModel):
    id: int
    name: str
    budgeted_amount: float
    currency_code: str | None
    tags: list[str]

    model_config = {"from_attributes": True}
