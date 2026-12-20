from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.budget_history import BudgetVersion
from app.domain.errors import Conflict, NotFound
from app.domain.expenses import BudgetedCategory, normalized_tags
from app.infrastructure.db.repositories.owned import OwnedResourceRepository
from app.models import BalanceSnapshot, BudgetRevision, ExpenseCategory, Transaction


class SqlExpenseCategoryRepository(OwnedResourceRepository[ExpenseCategory]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, ExpenseCategory, "expense_category")

    async def budget_versions(
        self, user_id: int, until: datetime | None
    ) -> list[BudgetVersion]:
        query = select(BudgetRevision).where(BudgetRevision.user_id == user_id)
        if until:
            query = query.where(BudgetRevision.changed_at < until)
        rows = await self._db.scalars(query.order_by(BudgetRevision.id))
        return [
            BudgetVersion(
                revision_id=row.id,
                category_id=row.category_id,
                category_name=row.category_name,
                amount=row.amount,
                currency_code=row.currency_code,
                changed_at=row.changed_at,
                is_baseline=row.is_baseline,
            )
            for row in rows
        ]

    async def assign_tag(self, user_id: int, category_ids: set[int], tag: str) -> None:
        categories = (
            await self._db.scalars(
                select(ExpenseCategory)
                .where(
                    ExpenseCategory.user_id == user_id,
                    ExpenseCategory.id.in_(category_ids),
                )
                .order_by(ExpenseCategory.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).all()
        if len(categories) != len(category_ids):
            raise NotFound("expense_category")

        untagged = []
        for category in categories:
            tags = normalized_tags(category.tags or [])
            if not tags:
                untagged.append(category)
            elif len(tags) != 1 or tags[0].casefold() != tag.casefold():
                raise Conflict(
                    "The selected categories have changed. Review the untagged list and try again."
                )
        for category in untagged:
            category.tags = [tag]
        await self._db.flush()

    async def budgeted(self, user_id: int) -> list[BudgetedCategory]:
        result = await self._db.execute(
            select(
                ExpenseCategory.id,
                ExpenseCategory.name,
                ExpenseCategory.budgeted_amount,
                ExpenseCategory.tags,
                ExpenseCategory.currency_code,
            )
            .where(ExpenseCategory.user_id == user_id)
            .order_by(ExpenseCategory.name)
        )
        return [
            BudgetedCategory(
                id=row.id,
                name=row.name,
                budgeted_amount=row.budgeted_amount,
                tags=normalized_tags(row.tags or []),
                currency_code=row.currency_code,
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
