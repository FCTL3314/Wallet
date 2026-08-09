from typing import Any, AsyncGenerator


from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from wallet_sdk.db.base import Base

from app.core.config import settings

engine = create_async_engine(settings.DATABASE_URL, echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession | Any, Any]:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


__all__ = ["Base", "async_session", "engine", "get_db"]
