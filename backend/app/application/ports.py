from datetime import date, datetime
from typing import Protocol

from app.domain.balances import AccountInfo, BalanceTimeline
from app.domain.budget_history import BudgetVersion
from app.domain.expenses import BudgetedCategory
from app.domain.income import IncomeMatrix, IncomeTransaction
from app.domain.money import RateResult
from app.domain.periods import GroupBy


class BalanceRepository(Protocol):
    async def timeline(
        self,
        user_id: int,
        at_dates: list[date],
        currency_id: int | None = None,
    ) -> BalanceTimeline: ...

    async def snapshot_dates(
        self, user_id: int, date_to: date | None = None
    ) -> list[date]: ...

    async def account_directory(self, user_id: int) -> dict[int, AccountInfo]: ...


class IncomeRepository(Protocol):
    async def matrix(
        self,
        user_id: int,
        date_from: date,
        date_to: date,
        group_by: GroupBy,
        currency_id: int | None = None,
    ) -> IncomeMatrix: ...

    async def transactions(
        self,
        user_id: int,
        date_from: date,
        date_to: date,
        currency_id: int | None = None,
    ) -> list[IncomeTransaction]: ...


class CurrencyRepository(Protocol):
    async def codes(self, user_id: int) -> list[str]: ...


class RateRepository(Protocol):
    async def for_dates(
        self,
        codes: list[str],
        at_dates: list[date],
        to_code: str,
        user_id: int | None = None,
    ) -> dict[date, dict[str, RateResult]]: ...

    async def latest(
        self,
        codes: list[str],
        to_code: str,
        user_id: int | None = None,
    ) -> dict[str, RateResult]: ...


class ExpenseCategoryRepository(Protocol):
    async def budgeted(self, user_id: int) -> list[BudgetedCategory]: ...
    async def budget_versions(
        self, user_id: int, until: datetime | None
    ) -> list[BudgetVersion]: ...


class ActivityRepository(Protocol):
    async def recorded_date_range(
        self, user_id: int
    ) -> tuple[date | None, date | None]: ...
