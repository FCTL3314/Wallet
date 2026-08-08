import enum
from dataclasses import dataclass

from app.domain.errors import CurrencyMismatch, ExpenseNotAllowed


class TransactionType(str, enum.Enum):
    income = "income"
    expense = "expense"


@dataclass(frozen=True)
class AccountCurrency:
    account_id: int
    currency_id: int


def ensure_recordable(tx_type: TransactionType | None) -> None:
    if tx_type == TransactionType.expense:
        raise ExpenseNotAllowed()


def ensure_currency_matches(account: AccountCurrency, currency_id: int) -> None:
    if account.currency_id != currency_id:
        raise CurrencyMismatch()


SORTABLE_FIELDS = frozenset({"date", "amount", "income_source", "storage_account"})


@dataclass(frozen=True)
class SortSpec:
    field: str | None
    descending: bool

    @classmethod
    def parse(cls, sort_by: str | None, sort_order: str | None) -> "SortSpec":
        return cls(
            field=sort_by if sort_by in SORTABLE_FIELDS else None,
            descending=sort_order != "asc",
        )
