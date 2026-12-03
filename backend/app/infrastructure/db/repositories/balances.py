from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.balances import AccountBalance, AccountInfo, BalanceTimeline
from app.models import BalanceSnapshot, Currency, StorageAccount, StorageLocation


class SqlBalanceRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def account_directory(self, user_id: int) -> dict[int, AccountInfo]:
        result = await self._db.execute(
            select(
                StorageAccount.id,
                StorageLocation.name,
                Currency.code,
                StorageAccount.track_balance,
            )
            .join(
                StorageLocation,
                StorageAccount.storage_location_id == StorageLocation.id,
            )
            .join(Currency, StorageAccount.currency_id == Currency.id)
            .where(StorageAccount.user_id == user_id)
        )
        return {
            account_id: AccountInfo(account_id, location, currency, track_balance)
            for account_id, location, currency, track_balance in result.all()
        }

    async def snapshot_dates(
        self, user_id: int, date_to: date | None = None
    ) -> list[date]:
        q = (
            select(BalanceSnapshot.date)
            .where(BalanceSnapshot.user_id == user_id)
            .distinct()
            .order_by(BalanceSnapshot.date)
        )
        if date_to is not None:
            q = q.where(BalanceSnapshot.date <= date_to)
        result = await self._db.execute(q)
        return list(result.scalars())

    async def timeline(
        self,
        user_id: int,
        at_dates: list[date],
        currency_id: int | None = None,
    ) -> BalanceTimeline:
        if not at_dates:
            return BalanceTimeline()

        q = (
            select(
                BalanceSnapshot.id,
                BalanceSnapshot.storage_account_id,
                BalanceSnapshot.date,
                BalanceSnapshot.amount,
                Currency.code.label("currency"),
            )
            .join(
                StorageAccount, BalanceSnapshot.storage_account_id == StorageAccount.id
            )
            .join(Currency, StorageAccount.currency_id == Currency.id)
            .where(
                BalanceSnapshot.user_id == user_id,
                BalanceSnapshot.date <= max(at_dates),
            )
            .order_by(
                BalanceSnapshot.storage_account_id,
                BalanceSnapshot.date,
                BalanceSnapshot.id,
            )
        )
        if currency_id is not None:
            q = q.where(Currency.id == currency_id)
        result = await self._db.execute(q)

        history: dict[int, list] = {}
        dates_by_account: dict[int, list[date]] = {}
        for row in result.all():
            history.setdefault(row.storage_account_id, []).append(row)
            dates_by_account.setdefault(row.storage_account_id, []).append(row.date)

        cursors = dict.fromkeys(history, 0)
        latest: dict[int, object] = {}
        per_date: dict[date, dict[int, AccountBalance]] = {}

        for at_date in sorted(set(at_dates)):
            for account_id, rows in history.items():
                i = cursors[account_id]
                while i < len(rows) and rows[i].date <= at_date:
                    latest[account_id] = rows[i]
                    i += 1
                cursors[account_id] = i

            per_date[at_date] = {
                account_id: AccountBalance(
                    currency=row.currency,
                    amount=Decimal(str(row.amount)),
                    as_of=row.date,
                    snapshot_id=row.id,
                )
                for account_id, row in latest.items()
            }

        return BalanceTimeline(per_date=per_date, dates_by_account=dates_by_account)
