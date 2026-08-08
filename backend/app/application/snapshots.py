from datetime import date
from typing import Any, Protocol

from app.domain.errors import NotFound


class BalanceSnapshotStore(Protocol):
    async def list_for_user(
        self,
        user_id: int,
        storage_account_id: int | None,
        date_from: date | None,
        date_to: date | None,
        limit: int,
        offset: int,
    ) -> list[Any]: ...
    async def get(self, user_id: int, snapshot_id: int) -> Any: ...
    async def owns_account(self, user_id: int, account_id: int) -> bool: ...
    async def create(self, user_id: int, data: dict) -> Any: ...
    async def update(self, user_id: int, snapshot_id: int, changes: dict) -> Any: ...
    async def delete(self, user_id: int, snapshot_id: int) -> None: ...


class BalanceSnapshotService:
    def __init__(self, store: BalanceSnapshotStore) -> None:
        self._store = store

    async def list_for_user(
        self,
        user_id: int,
        storage_account_id: int | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Any]:
        return await self._store.list_for_user(
            user_id, storage_account_id, date_from, date_to, limit, offset
        )

    async def create(self, user_id: int, data: dict) -> Any:
        await self._ensure_account(user_id, data.get("storage_account_id"))
        return await self._store.create(user_id, data)

    async def update(self, user_id: int, snapshot_id: int, changes: dict) -> Any:
        await self._ensure_account(user_id, changes.get("storage_account_id"))
        return await self._store.update(user_id, snapshot_id, changes)

    async def delete(self, user_id: int, snapshot_id: int) -> None:
        await self._store.delete(user_id, snapshot_id)

    async def _ensure_account(self, user_id: int, account_id: int | None) -> None:
        if account_id is not None and not await self._store.owns_account(
            user_id, account_id
        ):
            raise NotFound("storage_account")
