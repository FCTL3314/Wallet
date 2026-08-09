from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from app.domain.errors import (
    EmailTaken,
    InvalidCredentials,
    InvalidRefreshToken,
    WeakPassword,
)


@dataclass(frozen=True)
class TokenPair:
    access_token: str
    refresh_token: str


class UserStore(Protocol):
    async def by_email(self, email: str) -> Any | None: ...
    async def email_exists(self, email: str) -> bool: ...
    async def create(self, email: str, password_hash: str) -> Any: ...
    async def save(self) -> None: ...


class RefreshTokenStore(Protocol):
    async def by_hash(self, token_hash: str) -> Any | None: ...
    async def store(
        self, user_id: int, token_hash: str, expires_at: datetime
    ) -> None: ...
    async def purge_spent(self, user_id: int) -> None: ...


class PasswordHasher(Protocol):
    def hash(self, password: str) -> str: ...
    def verify(self, password: str, password_hash: str) -> bool: ...


class TokenFactory(Protocol):
    def access_token(self, user_id: int) -> str: ...
    def refresh_token(self) -> tuple[str, str]: ...
    def hash_refresh_token(self, raw: str) -> str: ...


class PasswordPolicy(Protocol):
    def violations(self, password: str) -> list[str]: ...


class AuthService:
    def __init__(
        self,
        users: UserStore,
        tokens: RefreshTokenStore,
        hasher: PasswordHasher,
        token_factory: TokenFactory,
        policy: PasswordPolicy,
        refresh_lifetime_days: int,
    ) -> None:
        self._users = users
        self._tokens = tokens
        self._hasher = hasher
        self._factory = token_factory
        self._policy = policy
        self._refresh_lifetime_days = refresh_lifetime_days

    async def register(self, email: str, password: str) -> tuple[Any, TokenPair]:
        self._enforce_policy(password)
        if await self._users.email_exists(email):
            raise EmailTaken()

        user = await self._users.create(email, self._hasher.hash(password))
        return user, await self._issue(user.id)

    async def login(self, email: str, password: str) -> tuple[Any, TokenPair]:
        user = await self._users.by_email(email)
        if user is None or not self._matches_password(user, password):
            raise InvalidCredentials()
        return user, await self._issue(user.id)

    async def rotate(self, raw_refresh_token: str | None) -> TokenPair:
        token = await self._live_token(raw_refresh_token)
        token.revoked = True
        return await self._issue(token.user_id)

    async def revoke(self, raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        token = await self._tokens.by_hash(
            self._factory.hash_refresh_token(raw_refresh_token)
        )
        if token and not token.revoked:
            token.revoked = True

    async def change_email(
        self, user: Any, current_password: str, new_email: str
    ) -> Any:
        self._verify(user, current_password)
        if await self._users.email_exists(new_email):
            raise EmailTaken()
        user.email = new_email
        await self._users.save()
        return user

    async def change_password(
        self, user: Any, current_password: str, new_password: str
    ) -> None:
        self._verify(user, current_password)
        self._enforce_policy(new_password)
        user.password_hash = self._hasher.hash(new_password)
        await self._users.save()

    async def update_preferences(self, user: Any, base_currency_code: str) -> Any:
        user.base_currency_code = base_currency_code
        await self._users.save()
        return user

    async def complete_onboarding(self, user: Any) -> Any:
        if user.onboarding_completed_at is None:
            user.onboarding_completed_at = datetime.now(timezone.utc)
            await self._users.save()
        return user

    async def issue_for(self, user_id: int) -> TokenPair:
        return await self._issue(user_id)

    async def _issue(self, user_id: int) -> TokenPair:
        await self._tokens.purge_spent(user_id)
        raw_refresh, hashed_refresh = self._factory.refresh_token()
        await self._tokens.store(
            user_id,
            hashed_refresh,
            datetime.now(timezone.utc) + timedelta(days=self._refresh_lifetime_days),
        )
        return TokenPair(self._factory.access_token(user_id), raw_refresh)

    async def _live_token(self, raw: str | None) -> Any:
        if not raw:
            raise InvalidRefreshToken()
        token = await self._tokens.by_hash(self._factory.hash_refresh_token(raw))
        if not token or token.revoked or token.expires_at < datetime.now(timezone.utc):
            raise InvalidRefreshToken()
        return token

    def _matches_password(self, user: Any, password: str) -> bool:
        stored: str | None = user.password_hash
        if stored is None:
            return False
        return self._hasher.verify(password, stored)

    def _verify(self, user: Any, password: str) -> None:
        if not self._matches_password(user, password):
            raise InvalidCredentials()

    def _enforce_policy(self, password: str) -> None:
        violations = self._policy.violations(password)
        if violations:
            raise WeakPassword(violations)
