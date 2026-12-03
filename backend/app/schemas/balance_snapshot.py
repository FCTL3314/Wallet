import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

SnapshotAmount = Annotated[Decimal, Field(max_digits=28, decimal_places=8)]


class BalanceSnapshotCreate(BaseModel):
    storage_account_id: int
    date: datetime.date
    amount: SnapshotAmount


class BalanceSnapshotUpdate(BaseModel):
    storage_account_id: int | None = None
    date: datetime.date | None = None
    amount: SnapshotAmount | None = None


class BalanceSnapshotResponse(BaseModel):
    id: int
    storage_account_id: int
    date: datetime.date
    amount: Decimal

    model_config = {"from_attributes": True}


class ReconciliationItem(BaseModel):
    account_id: int
    amount: SnapshotAmount
    expected_amount: SnapshotAmount | None


class ReconciliationWrite(BaseModel):
    date: datetime.date
    accounts: list[ReconciliationItem] = Field(min_length=1)

    @field_validator("accounts")
    @classmethod
    def unique_accounts(
        cls, items: list[ReconciliationItem]
    ) -> list[ReconciliationItem]:
        if len({item.account_id for item in items}) != len(items):
            raise ValueError("Each account can be recorded once per reconciliation.")
        return items


class ReconciliationAccountResponse(BaseModel):
    account_id: int
    label: str
    currency: str
    track_balance: bool
    previous_date: datetime.date | None
    previous_amount: float | None
    previous_amount_text: str | None
    last_recorded_date: datetime.date | None
    last_recorded_amount: float | None
    amount: float | None
    amount_text: str | None
    delta: float | None


class ReconciliationResponse(BaseModel):
    date: datetime.date
    previous_date: datetime.date | None
    accounts: list[ReconciliationAccountResponse]
    income_by_currency: dict[str, float]
    tracked_count: int
    recorded_count: int
    comparable_count: int
    estimated_spending: float | None
    reporting_currency: str | None
