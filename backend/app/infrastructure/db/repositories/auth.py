from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from wallet_sdk.db.models import RefreshToken
from wallet_sdk.db.models import User


class SqlUserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def by_email(self, email: str) -> User | None:
        result = await self._db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    async def email_exists(self, email: str) -> bool:
        result = await self._db.execute(select(User.id).where(User.email == email))
        return result.scalar_one_or_none() is not None

    async def create(self, email: str, password_hash: str) -> User:
        user = User(email=email, password_hash=password_hash)
        self._db.add(user)
        await self._db.flush()
        return user

    async def save(self) -> None:
        await self._db.flush()

    async def by_identity(self, identity_field: str, subject: str | int) -> User | None:
        result = await self._db.execute(
            select(User).where(getattr(User, identity_field) == subject)
        )
        return result.scalar_one_or_none()

    async def create_with_identity(
        self, identity_field: str, subject: str | int, email: str
    ) -> User:
        user = User(email=email, password_hash=None)
        setattr(user, identity_field, subject)
        self._db.add(user)
        await self._db.flush()
        return user


class SqlRefreshTokenRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def by_hash(self, token_hash: str) -> RefreshToken | None:
        result = await self._db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def store(self, user_id: int, token_hash: str, expires_at: datetime) -> None:
        self._db.add(
            RefreshToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        )
        await self._db.flush()

    async def purge_spent(self, user_id: int) -> None:
        await self._db.execute(
            delete(RefreshToken).where(
                RefreshToken.user_id == user_id,
                (RefreshToken.revoked.is_(True))
                | (RefreshToken.expires_at < datetime.now(timezone.utc)),
            )
        )
