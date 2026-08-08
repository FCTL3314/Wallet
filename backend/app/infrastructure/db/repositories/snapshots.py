from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_helpers import get_or_404
from app.models import BalanceSnapshot, StorageAccount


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

    async def create(self, user_id: int, data: dict) -> BalanceSnapshot:
        snapshot = BalanceSnapshot(**data, user_id=user_id)
        self._db.add(snapshot)
        await self._db.flush()
        await self._db.refresh(snapshot)
        return snapshot

    async def update(
        self, user_id: int, snapshot_id: int, changes: dict
    ) -> BalanceSnapshot:
        snapshot = await self.get(user_id, snapshot_id)
        for field, value in changes.items():
            setattr(snapshot, field, value)
        await self._db.flush()
        await self._db.refresh(snapshot)
        return snapshot

    async def delete(self, user_id: int, snapshot_id: int) -> None:
        await self._db.delete(await self.get(user_id, snapshot_id))
