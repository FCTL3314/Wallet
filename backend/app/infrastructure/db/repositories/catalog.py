from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.expenses import BudgetedCategory
from app.models import BalanceSnapshot, ExpenseCategory, Transaction


class SqlExpenseCategoryRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_for_user(self, user_id: int) -> list[BudgetedCategory]:
        result = await self._db.execute(
            select(
                ExpenseCategory.id,
                ExpenseCategory.name,
                ExpenseCategory.budgeted_amount,
                ExpenseCategory.tags,
            ).where(ExpenseCategory.user_id == user_id)
        )
        return [
            BudgetedCategory(
                id=row.id,
                name=row.name,
                budgeted_amount=row.budgeted_amount,
                tags=list(row.tags or []),
            )
            for row in result.all()
        ]


class SqlActivityRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def recorded_date_range(
        self, user_id: int
    ) -> tuple[date | None, date | None]:
        tx_row = (
            await self._db.execute(
                select(func.min(Transaction.date), func.max(Transaction.date)).where(
                    Transaction.user_id == user_id
                )
            )
        ).one()
        snap_row = (
            await self._db.execute(
                select(
                    func.min(BalanceSnapshot.date), func.max(BalanceSnapshot.date)
                ).where(BalanceSnapshot.user_id == user_id)
            )
        ).one()

        starts = [d for d in (tx_row[0], snap_row[0]) if d is not None]
        ends = [d for d in (tx_row[1], snap_row[1]) if d is not None]
        if not starts or not ends:
            return None, None
        return min(starts), max(ends)
