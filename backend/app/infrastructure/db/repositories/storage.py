from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.db_helpers import get_or_404
from app.models import Currency, StorageAccount, StorageLocation

_RELATIONS = (
    selectinload(StorageAccount.storage_location),
    selectinload(StorageAccount.currency),
)
_RELATION_NAMES = ["storage_location", "currency"]


class SqlStorageAccountRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_for_user(self, user_id: int) -> list[StorageAccount]:
        result = await self._db.execute(
            select(StorageAccount)
            .where(StorageAccount.user_id == user_id)
            .options(*_RELATIONS)
        )
        return list(result.scalars().all())

    async def get(self, user_id: int, account_id: int) -> StorageAccount:
        return await get_or_404(
            self._db,
            StorageAccount,
            account_id,
            user_id,
            "storage_account",
            options=list(_RELATIONS),
        )

    async def owns_location(self, user_id: int, location_id: int) -> bool:
        return await self._exists(StorageLocation, user_id, location_id)

    async def owns_currency(self, user_id: int, currency_id: int) -> bool:
        return await self._exists(Currency, user_id, currency_id)

    async def _exists(self, model: type, user_id: int, resource_id: int) -> bool:
        result = await self._db.execute(
            select(model.id).where(model.id == resource_id, model.user_id == user_id)
        )
        return result.scalar_one_or_none() is not None

    async def create(self, user_id: int, data: dict) -> StorageAccount:
        account = StorageAccount(**data, user_id=user_id)
        self._db.add(account)
        await self._db.flush()
        await self._db.refresh(account, attribute_names=_RELATION_NAMES)
        return account

    async def update(
        self, user_id: int, account_id: int, changes: dict
    ) -> StorageAccount:
        account = await self.get(user_id, account_id)
        for field, value in changes.items():
            setattr(account, field, value)
        await self._db.flush()
        await self._db.refresh(account, attribute_names=_RELATION_NAMES)
        return account

    async def delete(self, user_id: int, account_id: int) -> None:
        await self._db.delete(await self.get(user_id, account_id))
