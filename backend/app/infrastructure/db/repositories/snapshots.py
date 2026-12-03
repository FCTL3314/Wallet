from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.snapshots import ReconciliationBalance
from app.core.db_helpers import get_or_404
from app.domain.errors import Conflict, NotFound
from app.models import BalanceSnapshot, StorageAccount, User


class SqlBalanceSnapshotRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_for_user(
        self,
        user_id: int,
        storage_account_id: int | None,
        date_from: date | None,
        date_to: date | None,
        limit: int,
        offset: int,
    ) -> list[BalanceSnapshot]:
        q = (
            select(BalanceSnapshot)
            .where(BalanceSnapshot.user_id == user_id)
            .order_by(BalanceSnapshot.date.desc())
        )
        if storage_account_id:
            q = q.where(BalanceSnapshot.storage_account_id == storage_account_id)
        if date_from:
            q = q.where(BalanceSnapshot.date >= date_from)
        if date_to:
            q = q.where(BalanceSnapshot.date <= date_to)

        result = await self._db.execute(q.offset(offset).limit(limit))
        return list(result.scalars().all())

    async def get(self, user_id: int, snapshot_id: int) -> BalanceSnapshot:
        return await get_or_404(
            self._db, BalanceSnapshot, snapshot_id, user_id, "balance_snapshot"
        )

    async def owns_account(self, user_id: int, account_id: int) -> bool:
        result = await self._db.execute(
            select(StorageAccount.id).where(
                StorageAccount.id == account_id, StorageAccount.user_id == user_id
            )
        )
        return result.scalar_one_or_none() is not None

    async def _lock_writes(self, user_id: int) -> None:
        await self._db.execute(
            select(User.id).where(User.id == user_id).with_for_update(key_share=True)
        )

    async def _on_date(
        self, user_id: int, at_date: date, account_ids: set[int]
    ) -> dict[int, BalanceSnapshot]:
        existing = await self._db.scalars(
            select(BalanceSnapshot)
            .where(
                BalanceSnapshot.user_id == user_id,
                BalanceSnapshot.date == at_date,
                BalanceSnapshot.storage_account_id.in_(account_ids),
            )
            .order_by(BalanceSnapshot.id)
            .execution_options(populate_existing=True)
        )
        return {snapshot.storage_account_id: snapshot for snapshot in existing}

    async def reconcile(
        self, user_id: int, at_date: date, balances: list[ReconciliationBalance]
    ) -> None:
        await self._lock_writes(user_id)
        account_ids = {row.account_id for row in balances}
        owned = await self._db.scalars(
            select(StorageAccount.id).where(
                StorageAccount.user_id == user_id, StorageAccount.id.in_(account_ids)
            )
        )
        if set(owned) != account_ids:
            raise NotFound("storage_account")
        existing = await self._on_date(user_id, at_date, account_ids)
        for row in balances:
            snapshot = existing.get(row.account_id)
            amount = snapshot.amount if snapshot is not None else None
            if amount != row.expected_amount and amount != row.amount:
                raise Conflict("A balance changed. Reload this date before saving.")
        for row in balances:
            snapshot = existing.get(row.account_id)
            if snapshot is None:
                self._db.add(
                    BalanceSnapshot(
                        user_id=user_id,
                        storage_account_id=row.account_id,
                        date=at_date,
                        amount=row.amount,
                    )
                )
            else:
                snapshot.amount = row.amount
        await self._db.flush()

    async def create(self, user_id: int, data: dict) -> BalanceSnapshot:
        await self._lock_writes(user_id)
        if await self._on_date(user_id, data["date"], {data["storage_account_id"]}):
            raise Conflict("A balance already exists for this account and date.")
        snapshot = BalanceSnapshot(**data, user_id=user_id)
        self._db.add(snapshot)
        await self._db.flush()
        await self._db.refresh(snapshot)
        return snapshot

    async def update(
        self, user_id: int, snapshot_id: int, changes: dict
    ) -> BalanceSnapshot:
        await self._lock_writes(user_id)
        snapshot = await self.get(user_id, snapshot_id)
        at_date = changes.get("date", snapshot.date)
        account_id = changes.get("storage_account_id", snapshot.storage_account_id)
        if (at_date, account_id) != (snapshot.date, snapshot.storage_account_id):
            if await self._on_date(user_id, at_date, {account_id}):
                raise Conflict("A balance already exists for this account and date.")
        for field, value in changes.items():
            setattr(snapshot, field, value)
        await self._db.flush()
        await self._db.refresh(snapshot)
        return snapshot

    async def delete(self, user_id: int, snapshot_id: int) -> None:
        await self._lock_writes(user_id)
        await self._db.delete(await self.get(user_id, snapshot_id))
