from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.container import Currencies
from app.core.dependencies import get_current_user
from app.models import User
from app.schemas.currency import (
    CatalogCurrencyResponse,
    CurrencyCreate,
    CurrencyResponse,
    CurrencyUpdate,
)

router = APIRouter(prefix="/currencies", tags=["currencies"])

CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/catalog", response_model=list[CatalogCurrencyResponse])
async def list_catalog_currencies(
    service: Currencies,
    search: Annotated[str | None, Query(max_length=50)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
):
    return await service.browse_catalog(search, limit)


@router.get("/", response_model=list[CurrencyResponse])
async def list_currencies(user: CurrentUser, service: Currencies):
    return await service.list_for_user(user.id)


@router.post("/", response_model=CurrencyResponse, status_code=status.HTTP_201_CREATED)
async def create_currency(body: CurrencyCreate, user: CurrentUser, service: Currencies):
    return await service.create(
        user.id, body.catalog_id, body.code, body.symbol, body.name
    )


@router.put("/{currency_id}", response_model=CurrencyResponse)
async def update_currency(
    currency_id: int, body: CurrencyUpdate, user: CurrentUser, service: Currencies
):
    return await service.update(
        user.id, currency_id, body.model_dump(exclude_unset=True)
    )


@router.delete("/{currency_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_currency(currency_id: int, user: CurrentUser, service: Currencies):
    await service.delete(user.id, currency_id)
