from datetime import date
from typing import Any

from sqlalchemy import Select, asc, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_helpers import get_or_404
from app.domain.transactions import AccountCurrency, SortSpec, TransactionType
from app.models import (
    Currency,
    ExpenseCategory,
    IncomeSource,
    StorageAccount,
    StorageLocation,
    Transaction,
)


class TransactionFilters:
    def __init__(
        self,
        tx_type: TransactionType | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        income_source_id: int | None = None,
        expense_category_id: int | None = None,
        storage_account_id: int | None = None,
    ) -> None:
        self.tx_type = tx_type
        self.date_from = date_from
        self.date_to = date_to
        self.income_source_id = income_source_id
        self.expense_category_id = expense_category_id
        self.storage_account_id = storage_account_id

    def apply(self, stmt: Select) -> Select:
        if self.tx_type:
            stmt = stmt.where(Transaction.type == self.tx_type)
        if self.date_from:
            stmt = stmt.where(Transaction.date >= self.date_from)
        if self.date_to:
            stmt = stmt.where(Transaction.date <= self.date_to)
        if self.income_source_id:
            stmt = stmt.where(Transaction.income_source_id == self.income_source_id)
        if self.expense_category_id:
            stmt = stmt.where(
                Transaction.expense_category_id == self.expense_category_id
            )
        if self.storage_account_id:
            stmt = stmt.where(Transaction.storage_account_id == self.storage_account_id)
        return stmt


class SqlTransactionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def account_currency(
        self, user_id: int, account_id: int
    ) -> AccountCurrency | None:
        result = await self._db.execute(
            select(StorageAccount.id, StorageAccount.currency_id).where(
                StorageAccount.id == account_id, StorageAccount.user_id == user_id
            )
        )
        row = result.one_or_none()
        return AccountCurrency(row[0], row[1]) if row else None

    async def owns_income_source(self, user_id: int, source_id: int) -> bool:
        return await self._exists(IncomeSource, user_id, source_id)

    async def owns_expense_category(self, user_id: int, category_id: int) -> bool:
        return await self._exists(ExpenseCategory, user_id, category_id)

    async def _exists(self, model: Any, user_id: int, resource_id: int) -> bool:
        result = await self._db.execute(
            select(model.id).where(model.id == resource_id, model.user_id == user_id)
        )
        return result.scalar_one_or_none() is not None

    async def get(self, user_id: int, transaction_id: int) -> Transaction:
        return await get_or_404(
            self._db, Transaction, transaction_id, user_id, "transaction"
        )

    async def list_for_user(
        self,
        user_id: int,
        filters: TransactionFilters,
        sort: SortSpec,
        limit: int,
        offset: int,
    ) -> list[Transaction]:
        q = select(Transaction).where(Transaction.user_id == user_id)
        q = self._ordered(q, sort)
        q = filters.apply(q).offset(offset).limit(limit)
        result = await self._db.execute(q)
        return list(result.scalars().all())

    def _ordered(self, q: Select, sort: SortSpec) -> Select:
        order = desc if sort.descending else asc

        if sort.field == "income_source":
            return q.outerjoin(
                IncomeSource, Transaction.income_source_id == IncomeSource.id
            ).order_by(order(IncomeSource.name))
        if sort.field == "storage_account":
            return (
                q.join(
                    StorageAccount, Transaction.storage_account_id == StorageAccount.id
                )
                .join(
                    StorageLocation,
                    StorageAccount.storage_location_id == StorageLocation.id,
                )
                .order_by(order(StorageLocation.name))
            )
        if sort.field == "amount":
            return q.order_by(order(Transaction.amount))
        if sort.field == "date":
            return q.order_by(order(Transaction.date), order(Transaction.id))
        return q.order_by(Transaction.date.desc(), Transaction.id.desc())

    async def totals_by_currency(
        self, user_id: int, filters: TransactionFilters
    ) -> list[Any]:
        amount_sum = func.coalesce(func.sum(Transaction.amount), 0).label(
            "total_amount"
        )
        matched_count = func.count(Transaction.id).label("matched_count")

        q = (
            select(
                Currency.id.label("currency_id"),
                Currency.code.label("currency_code"),
                amount_sum,
                matched_count,
            )
            .join(Currency, Transaction.currency_id == Currency.id)
            .where(Transaction.user_id == user_id)
        )
        q = (
            filters.apply(q)
            .group_by(Currency.id, Currency.code)
            .order_by(desc(amount_sum), asc(Currency.code))
        )
        return list((await self._db.execute(q)).all())

    async def add(self, transaction: Transaction) -> Transaction:
        self._db.add(transaction)
        await self._db.flush()
        await self._db.refresh(transaction)
        return transaction

    async def save(self, transaction: Transaction) -> Transaction:
        await self._db.flush()
        await self._db.refresh(transaction)
        return transaction

    async def delete(self, transaction: Transaction) -> None:
        await self._db.delete(transaction)
