from typing import Any, Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db_helpers import get_or_404

T = TypeVar("T")


class OwnedResourceRepository(Generic[T]):
    def __init__(self, db: AsyncSession, model: type[T], resource_name: str) -> None:
        self._db = db
        self._model = model
        self._resource_name = resource_name

    async def list_for_user(
        self, user_id: int, options: list[Any] | None = None
    ) -> list[T]:
        q = select(self._model).where(self._model.user_id == user_id)
        if options:
            q = q.options(*options)
        result = await self._db.execute(q)
        return list(result.scalars().all())

    async def get(
        self, user_id: int, resource_id: int, options: list[Any] | None = None
    ) -> T:
        return await get_or_404(
            self._db,
            self._model,
            resource_id,
            user_id,
            self._resource_name,
            options=options,
        )

    async def create(self, user_id: int, data: dict) -> T:
        obj = self._model(**data, user_id=user_id)
        self._db.add(obj)
        await self._db.flush()
        await self._db.refresh(obj)
        return obj

    async def update(self, user_id: int, resource_id: int, changes: dict) -> T:
        obj = await self.get(user_id, resource_id)
        for field, value in changes.items():
            setattr(obj, field, value)
        await self._db.flush()
        await self._db.refresh(obj)
        return obj

    async def delete(self, user_id: int, resource_id: int) -> None:
        await self._db.delete(await self.get(user_id, resource_id))
