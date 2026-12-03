from datetime import date
from decimal import Decimal

from sqlalchemy import DateTime, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.income import OTHER_SOURCE, IncomeMatrix, IncomeTransaction
from app.domain.periods import GroupBy
from app.models import (
    Currency,
    IncomeSource,
    StorageAccount,
    StorageLocation,
    Transaction,
)
from wallet_sdk.enums import TransactionType


def _period_expression(group_by: GroupBy):
    return func.date_trunc(group_by.value, cast(Transaction.date, DateTime()))


class SqlIncomeRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def matrix(
        self,
        user_id: int,
        date_from: date,
        date_to: date,
        group_by: GroupBy,
        currency_id: int | None = None,
    ) -> IncomeMatrix:
        period = _period_expression(group_by).label("period")
        q = (
            select(
                period,
                IncomeSource.name.label("source"),
                Currency.code.label("currency"),
                func.coalesce(func.sum(Transaction.amount), 0).label("total"),
            )
            .join(Currency, Transaction.currency_id == Currency.id)
            .join(
                IncomeSource,
                Transaction.income_source_id == IncomeSource.id,
                isouter=True,
            )
            .where(
                Transaction.user_id == user_id,
                Transaction.type == TransactionType.income,
                Transaction.date >= date_from,
                Transaction.date <= date_to,
            )
            .group_by("period", IncomeSource.name, Currency.code)
            .order_by("period")
        )
        if currency_id is not None:
            q = q.where(Transaction.currency_id == currency_id)

        result = await self._db.execute(q)

        matrix = IncomeMatrix()
        for row in result.all():
            if row.period is None:
                continue
            matrix.add(
                row.period.date().isoformat(),
                row.source or OTHER_SOURCE,
                row.currency,
                Decimal(str(row.total)),
            )
        return matrix

    async def transactions(
        self,
        user_id: int,
        date_from: date,
        date_to: date,
        currency_id: int | None = None,
    ) -> list[IncomeTransaction]:
        q = (
            select(
                Transaction.id,
                Transaction.date,
                Transaction.amount,
                Transaction.description,
                Currency.code.label("currency"),
                IncomeSource.name.label("source"),
                StorageLocation.name.label("location"),
            )
            .join(Currency, Transaction.currency_id == Currency.id)
            .join(
                IncomeSource,
                Transaction.income_source_id == IncomeSource.id,
                isouter=True,
            )
            .join(StorageAccount, Transaction.storage_account_id == StorageAccount.id)
            .join(
                StorageLocation,
                StorageAccount.storage_location_id == StorageLocation.id,
            )
            .where(
                Transaction.user_id == user_id,
                Transaction.type == TransactionType.income,
                Transaction.date >= date_from,
                Transaction.date <= date_to,
            )
            .order_by(Transaction.date, Transaction.id)
        )
        if currency_id is not None:
            q = q.where(Transaction.currency_id == currency_id)

        result = await self._db.execute(q)
        return [
            IncomeTransaction(
                id=row.id,
                date=row.date,
                amount=row.amount,
                currency=row.currency,
                source=row.source or OTHER_SOURCE,
                account=f"{row.location} {row.currency}",
                description=row.description,
            )
            for row in result.all()
        ]
