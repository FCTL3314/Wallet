import secrets
from urllib.parse import quote

from fastapi import APIRouter, Cookie
from fastapi.responses import RedirectResponse

from app.api.container import OAuth
from app.api.cookies import set_auth_cookies
from app.application.oauth import EmailAlreadyRegistered, OAuthSignIn
from app.core.config import settings
from app.infrastructure.oauth.providers import PROVIDERS, OAuthProvider

router = APIRouter(prefix="/auth", tags=["oauth"])

STATE_COOKIE = "oauth_state"
STATE_TTL_SECONDS = 300


def _error_redirect(reason: str) -> RedirectResponse:
    redirect = RedirectResponse(
        url=f"{settings.FRONTEND_URL}/oauth/callback?error={quote(reason)}",
        status_code=302,
    )
    redirect.delete_cookie(STATE_COOKIE, path="/")
    return redirect


def _start(provider: OAuthProvider) -> RedirectResponse:
    state = secrets.token_urlsafe(16)
    response = RedirectResponse(url=provider.authorize_url(state), status_code=302)
    response.set_cookie(
        key=STATE_COOKIE,
        value=state,
        httponly=True,
        samesite="lax",
        max_age=STATE_TTL_SECONDS,
        path="/",
    )
    return response


async def _complete(
    provider: OAuthProvider,
    sign_in: OAuthSignIn,
    code: str,
    state: str,
    state_cookie: str | None,
) -> RedirectResponse:
    if not state_cookie or state != state_cookie:
        return _error_redirect("state")

    profile = await provider.fetch_profile(code)
    if not profile:
        return _error_redirect("profile")

    try:
        _, tokens = await sign_in.execute(provider.identity_field, profile)
    except EmailAlreadyRegistered:
        return _error_redirect("email_taken")

    redirect = RedirectResponse(
        url=f"{settings.FRONTEND_URL}/oauth/callback", status_code=302
    )
    set_auth_cookies(redirect, tokens)
    redirect.delete_cookie(STATE_COOKIE, path="/")
    return redirect


@router.get("/github")
async def github_login():
    return _start(PROVIDERS["github"])


@router.get("/github/callback")
async def github_callback(
    code: str,
    sign_in: OAuth,
    state: str = "",
    state_cookie: str | None = Cookie(default=None, alias=STATE_COOKIE),
):
    return await _complete(PROVIDERS["github"], sign_in, code, state, state_cookie)


@router.get("/google")
async def google_login():
    return _start(PROVIDERS["google"])


@router.get("/google/callback")
async def google_callback(
    code: str,
    sign_in: OAuth,
    state: str = "",
    state_cookie: str | None = Cookie(default=None, alias=STATE_COOKIE),
):
    return await _complete(PROVIDERS["google"], sign_in, code, state, state_cookie)
