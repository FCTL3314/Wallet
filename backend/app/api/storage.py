from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.container import StorageAccounts
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.infrastructure.db.repositories.owned import OwnedResourceRepository
from app.models import StorageLocation, User
from app.schemas.storage import (
    StorageAccountCreate,
    StorageAccountResponse,
    StorageAccountUpdate,
    StorageLocationCreate,
    StorageLocationResponse,
    StorageLocationUpdate,
)

router = APIRouter(tags=["storage"])

CurrentUser = Annotated[User, Depends(get_current_user)]


def location_repository(
    db: AsyncSession = Depends(get_db),
) -> OwnedResourceRepository[StorageLocation]:
    return OwnedResourceRepository(db, StorageLocation, "storage_location")


Locations = Annotated[
    OwnedResourceRepository[StorageLocation], Depends(location_repository)
]


@router.get("/storage-locations/", response_model=list[StorageLocationResponse])
async def list_locations(user: CurrentUser, repo: Locations):
    return await repo.list_for_user(user.id)


@router.post(
    "/storage-locations/",
    response_model=StorageLocationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_location(
    body: StorageLocationCreate, user: CurrentUser, repo: Locations
):
    return await repo.create(user.id, body.model_dump())


@router.put("/storage-locations/{location_id}", response_model=StorageLocationResponse)
async def update_location(
    location_id: int,
    body: StorageLocationUpdate,
    user: CurrentUser,
    repo: Locations,
):
    return await repo.update(user.id, location_id, body.model_dump(exclude_unset=True))


@router.delete(
    "/storage-locations/{location_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_location(location_id: int, user: CurrentUser, repo: Locations):
    await repo.delete(user.id, location_id)


@router.get("/storage-accounts/", response_model=list[StorageAccountResponse])
async def list_accounts(user: CurrentUser, service: StorageAccounts):
    return await service.list_for_user(user.id)


@router.post(
    "/storage-accounts/",
    response_model=StorageAccountResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_account(
    body: StorageAccountCreate, user: CurrentUser, service: StorageAccounts
):
    return await service.create(user.id, body.model_dump())


@router.put("/storage-accounts/{account_id}", response_model=StorageAccountResponse)
async def update_account(
    account_id: int,
    body: StorageAccountUpdate,
    user: CurrentUser,
    service: StorageAccounts,
):
    return await service.update(
        user.id, account_id, body.model_dump(exclude_unset=True)
    )


@router.delete("/storage-accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(account_id: int, user: CurrentUser, service: StorageAccounts):
    await service.delete(user.id, account_id)
