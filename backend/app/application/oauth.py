from typing import Any, Protocol

from app.application.auth import AuthService, TokenPair
from app.domain.oauth import OAuthProfile, may_adopt_email


class OAuthIdentityStore(Protocol):
    async def by_identity(
        self, identity_field: str, subject: str | int
    ) -> Any | None: ...

    async def email_exists(self, email: str) -> bool: ...

    async def create_with_identity(
        self, identity_field: str, subject: str | int, email: str
    ) -> Any: ...


class EmailAlreadyRegistered(Exception): ...


class OAuthSignIn:
    def __init__(self, identities: OAuthIdentityStore, auth: AuthService) -> None:
        self._identities = identities
        self._auth = auth

    async def execute(
        self, identity_field: str, profile: OAuthProfile
    ) -> tuple[Any, TokenPair]:
        user = await self._identities.by_identity(identity_field, profile.subject)

        if user is None:
            if not may_adopt_email(await self._identities.email_exists(profile.email)):
                raise EmailAlreadyRegistered()
            user = await self._identities.create_with_identity(
                identity_field, profile.subject, profile.email
            )

        return user, await self._auth.issue_for(user.id)
