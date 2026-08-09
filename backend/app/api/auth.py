from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response, status

from app.api.container import Auth
from app.api.cookies import clear_auth_cookies, set_auth_cookies
from app.core.dependencies import get_current_user
from wallet_sdk.db.models import User
from app.schemas.auth import (
    ChangeEmailRequest,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    UpdatePreferencesRequest,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["auth"])

CurrentUser = Annotated[User, Depends(get_current_user)]
RefreshCookie = Annotated[str | None, Cookie()]


@router.post(
    "/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED
)
async def register(body: RegisterRequest, response: Response, service: Auth):
    user, tokens = await service.register(body.email, body.password)
    set_auth_cookies(response, tokens)
    return user


@router.post("/login", response_model=UserResponse)
async def login(body: LoginRequest, response: Response, service: Auth):
    user, tokens = await service.login(body.email, body.password)
    set_auth_cookies(response, tokens)
    return user


@router.post("/refresh", status_code=status.HTTP_204_NO_CONTENT)
async def refresh(
    response: Response, service: Auth, refresh_token: RefreshCookie = None
):
    set_auth_cookies(response, await service.rotate(refresh_token))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response, service: Auth, refresh_token: RefreshCookie = None
):
    await service.revoke(refresh_token)
    clear_auth_cookies(response)


@router.get("/me", response_model=UserResponse)
async def me(user: CurrentUser):
    return user


@router.post("/me/complete-onboarding", response_model=UserResponse)
async def complete_onboarding(user: CurrentUser, service: Auth):
    return await service.complete_onboarding(user)


@router.patch("/me/email", response_model=UserResponse)
async def change_email(body: ChangeEmailRequest, user: CurrentUser, service: Auth):
    return await service.change_email(user, body.current_password, body.new_email)


@router.patch("/me/preferences", response_model=UserResponse)
async def update_preferences(
    body: UpdatePreferencesRequest, user: CurrentUser, service: Auth
):
    return await service.update_preferences(user, body.base_currency_code)


@router.patch("/me/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    body: ChangePasswordRequest, user: CurrentUser, service: Auth
):
    await service.change_password(user, body.current_password, body.new_password)
