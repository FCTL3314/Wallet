from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Protocol

from app.domain.errors import NotFound


@dataclass(frozen=True)
class ReconciliationBalance:
    account_id: int
    amount: Decimal
    expected_amount: Decimal | None


class BalanceSnapshotStore[SnapshotT](Protocol):
    async def list_for_user(
        self,
        user_id: int,
        storage_account_id: int | None,
        date_from: date | None,
        date_to: date | None,
        limit: int,
        offset: int,
    ) -> list[SnapshotT]: ...
    async def get(self, user_id: int, snapshot_id: int) -> SnapshotT: ...
    async def owns_account(self, user_id: int, account_id: int) -> bool: ...
    async def create(self, user_id: int, data: dict[str, Any]) -> SnapshotT: ...
    async def update(
        self, user_id: int, snapshot_id: int, changes: dict[str, Any]
    ) -> SnapshotT: ...
    async def delete(self, user_id: int, snapshot_id: int) -> None: ...
    async def reconcile(
        self, user_id: int, at_date: date, balances: list[ReconciliationBalance]
    ) -> None: ...


class BalanceSnapshotService[SnapshotT]:
    def __init__(self, store: BalanceSnapshotStore[SnapshotT]) -> None:
        self._store = store

    async def reconcile(
        self, user_id: int, at_date: date, balances: list[ReconciliationBalance]
    ) -> None:
        await self._store.reconcile(user_id, at_date, balances)

    async def list_for_user(
        self,
        user_id: int,
        storage_account_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[SnapshotT]:
        return await self._store.list_for_user(
            user_id, storage_account_id, date_from, date_to, limit, offset
        )

    async def create(self, user_id: int, data: dict[str, Any]) -> SnapshotT:
        await self._ensure_account(user_id, data.get("storage_account_id"))
        return await self._store.create(user_id, data)

    async def update(
        self, user_id: int, snapshot_id: int, changes: dict[str, Any]
    ) -> SnapshotT:
        await self._ensure_account(user_id, changes.get("storage_account_id"))
        return await self._store.update(user_id, snapshot_id, changes)

    async def delete(self, user_id: int, snapshot_id: int) -> None:
        await self._store.delete(user_id, snapshot_id)

    async def _ensure_account(self, user_id: int, account_id: int | None) -> None:
        if account_id is not None and not await self._store.owns_account(
            user_id, account_id
        ):
            raise NotFound("storage_account")
