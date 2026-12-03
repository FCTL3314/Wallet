from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class AccountInfo:
    account_id: int
    location: str
    currency: str
    track_balance: bool = True

    @property
    def label(self) -> str:
        return f"{self.location} {self.currency}"


def account_label(directory: dict[int, AccountInfo], account_id: int) -> str:
    info = directory.get(account_id)
    return info.label if info else f"Account #{account_id}"


@dataclass(frozen=True)
class AccountBalance:
    currency: str
    amount: Decimal
    as_of: date
    snapshot_id: int

    @property
    def amount_text(self) -> str:
        whole, _, fraction = format(self.amount, "f").partition(".")
        return f"{whole}.{fraction.rstrip('0').ljust(2, '0')}"


@dataclass
class BalanceTimeline:
    per_date: dict[date, dict[int, AccountBalance]] = field(default_factory=dict)
    dates_by_account: dict[int, list[date]] = field(default_factory=dict)

    def balances_at(self, at_date: date) -> dict[int, AccountBalance]:
        return self.per_date.get(at_date, {})

    def remeasured_accounts(self, start: date, end: date) -> set[int]:
        return {
            account_id
            for account_id, dates in self.dates_by_account.items()
            if any(start <= d <= end for d in dates)
        }


def totals_by_currency(accounts: dict[int, AccountBalance]) -> dict[str, Decimal]:
    totals: dict[str, Decimal] = {}
    for balance in accounts.values():
        totals[balance.currency] = (
            totals.get(balance.currency, Decimal("0")) + balance.amount
        )
    return totals


@dataclass(frozen=True)
class AccountMovement:
    account_id: int
    currency: str
    opening: AccountBalance | None
    closing: AccountBalance | None
    delta: Decimal
    is_opening_capital: bool


def account_movements(
    prev_accounts: dict[int, AccountBalance],
    cur_accounts: dict[int, AccountBalance],
) -> list[AccountMovement]:
    movements: list[AccountMovement] = []

    for account_id in sorted(set(prev_accounts) | set(cur_accounts)):
        opening = prev_accounts.get(account_id)
        closing = cur_accounts.get(account_id)
        reference = closing or opening
        if reference is None:
            continue

        movements.append(
            AccountMovement(
                account_id=account_id,
                currency=reference.currency,
                opening=opening,
                closing=closing,
                delta=(
                    closing.amount - opening.amount
                    if opening is not None and closing is not None
                    else Decimal("0")
                ),
                is_opening_capital=opening is None and closing is not None,
            )
        )

    return movements


def split_balance_movement(
    prev_accounts: dict[int, AccountBalance],
    cur_accounts: dict[int, AccountBalance],
) -> tuple[dict[str, Decimal], dict[str, Decimal]]:
    balance_change: dict[str, Decimal] = {}
    opening_capital: dict[str, Decimal] = {}

    for movement in account_movements(prev_accounts, cur_accounts):
        if movement.closing is None:
            continue
        if movement.is_opening_capital:
            bucket, amount = opening_capital, movement.closing.amount
        else:
            bucket, amount = balance_change, movement.delta
        bucket[movement.currency] = bucket.get(movement.currency, Decimal("0")) + amount

    return balance_change, opening_capital
