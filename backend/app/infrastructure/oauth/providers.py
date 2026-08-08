from typing import Protocol
from urllib.parse import urlencode

import httpx

from app.core.config import settings
from app.domain.oauth import OAuthProfile


class OAuthProvider(Protocol):
    key: str
    identity_field: str

    def authorize_url(self, state: str) -> str: ...

    async def fetch_profile(self, code: str) -> OAuthProfile | None: ...


class GitHubProvider:
    key = "github"
    identity_field = "github_id"

    def authorize_url(self, state: str) -> str:
        query = urlencode(
            {
                "client_id": settings.GITHUB_CLIENT_ID,
                "redirect_uri": settings.GITHUB_REDIRECT_URI,
                "scope": "user:email",
                "state": state,
            }
        )
        return f"https://github.com/login/oauth/authorize?{query}"

    async def fetch_profile(self, code: str) -> OAuthProfile | None:
        async with httpx.AsyncClient() as client:
            token_resp = await client.post(
                "https://github.com/login/oauth/access_token",
                json={
                    "client_id": settings.GITHUB_CLIENT_ID,
                    "client_secret": settings.GITHUB_CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": settings.GITHUB_REDIRECT_URI,
                },
                headers={"Accept": "application/json"},
            )
            if token_resp.status_code != 200:
                return None

            access_token = token_resp.json().get("access_token")
            if not access_token:
                return None

            headers = {
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json",
            }
            user_resp = await client.get("https://api.github.com/user", headers=headers)
            if user_resp.status_code != 200:
                return None

            user_data = user_resp.json()
            github_id = user_data.get("id")
            email = user_data.get("email") or await self._primary_email(client, headers)

            if not github_id or not email:
                return None
            return OAuthProfile(subject=github_id, email=email)

    async def _primary_email(
        self, client: httpx.AsyncClient, headers: dict
    ) -> str | None:
        resp = await client.get("https://api.github.com/user/emails", headers=headers)
        if resp.status_code != 200:
            return None
        for entry in resp.json():
            if entry.get("primary") and entry.get("verified"):
                return entry.get("email")
        return None


class GoogleProvider:
    key = "google"
    identity_field = "google_sub"

    def authorize_url(self, state: str) -> str:
        query = urlencode(
            {
                "client_id": settings.GOOGLE_CLIENT_ID,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "response_type": "code",
                "scope": "openid email",
                "state": state,
            }
        )
        return f"https://accounts.google.com/o/oauth2/v2/auth?{query}"

    async def fetch_profile(self, code: str) -> OAuthProfile | None:
        async with httpx.AsyncClient() as client:
            token_resp = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
            if token_resp.status_code != 200:
                return None

            access_token = token_resp.json().get("access_token")
            if not access_token:
                return None

            userinfo_resp = await client.get(
                "https://www.googleapis.com/oauth2/v3/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if userinfo_resp.status_code != 200:
                return None

            info = userinfo_resp.json()
            if info.get("email_verified") is not True:
                return None

            sub, email = info.get("sub"), info.get("email")
            if not sub or not email:
                return None
            return OAuthProfile(subject=sub, email=email)


PROVIDERS: dict[str, OAuthProvider] = {
    provider.key: provider for provider in (GitHubProvider(), GoogleProvider())
}
