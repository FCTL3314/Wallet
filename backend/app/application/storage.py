from typing import Any, Protocol

from app.domain.errors import NotFound


class StorageAccountStore[AccountT](Protocol):
    async def list_for_user(self, user_id: int) -> list[AccountT]: ...
    async def get(self, user_id: int, account_id: int) -> AccountT: ...
    async def owns_location(self, user_id: int, location_id: int) -> bool: ...
    async def owns_currency(self, user_id: int, currency_id: int) -> bool: ...
    async def create(self, user_id: int, data: dict[str, Any]) -> AccountT: ...
    async def update(
        self, user_id: int, account_id: int, changes: dict[str, Any]
    ) -> AccountT: ...
    async def delete(self, user_id: int, account_id: int) -> None: ...


class StorageAccountService[AccountT]:
    def __init__(self, store: StorageAccountStore[AccountT]) -> None:
        self._store = store

    async def list_for_user(self, user_id: int) -> list[AccountT]:
        return await self._store.list_for_user(user_id)

    async def create(self, user_id: int, data: dict[str, Any]) -> AccountT:
        await self._ensure_location(user_id, data.get("storage_location_id"))
        await self._ensure_currency(user_id, data.get("currency_id"))
        return await self._store.create(user_id, data)

    async def update(
        self, user_id: int, account_id: int, changes: dict[str, Any]
    ) -> AccountT:
        await self._ensure_location(user_id, changes.get("storage_location_id"))
        return await self._store.update(user_id, account_id, changes)

    async def delete(self, user_id: int, account_id: int) -> None:
        await self._store.delete(user_id, account_id)

    async def _ensure_location(self, user_id: int, location_id: int | None) -> None:
        if location_id is not None and not await self._store.owns_location(
            user_id, location_id
        ):
            raise NotFound("storage_location")

    async def _ensure_currency(self, user_id: int, currency_id: int | None) -> None:
        if currency_id is not None and not await self._store.owns_currency(
            user_id, currency_id
        ):
            raise NotFound("currency")
