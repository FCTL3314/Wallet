from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.container import BalanceSnapshots
from app.core.dependencies import get_current_user
from app.models import User
from app.schemas.balance_snapshot import (
    BalanceSnapshotCreate,
    BalanceSnapshotResponse,
    BalanceSnapshotUpdate,
)

router = APIRouter(prefix="/balance-snapshots", tags=["balance-snapshots"])

CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/", response_model=list[BalanceSnapshotResponse])
async def list_snapshots(
    user: CurrentUser,
    service: BalanceSnapshots,
    storage_account_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: Annotated[int, Query(le=1000)] = 100,
    offset: int = 0,
):
    return await service.list_for_user(
        user.id, storage_account_id, date_from, date_to, limit, offset
    )


@router.post(
    "/", response_model=BalanceSnapshotResponse, status_code=status.HTTP_201_CREATED
)
async def create_snapshot(
    body: BalanceSnapshotCreate, user: CurrentUser, service: BalanceSnapshots
):
    return await service.create(user.id, body.model_dump())


@router.put("/{snapshot_id}", response_model=BalanceSnapshotResponse)
async def update_snapshot(
    snapshot_id: int,
    body: BalanceSnapshotUpdate,
    user: CurrentUser,
    service: BalanceSnapshots,
):
    return await service.update(
        user.id, snapshot_id, body.model_dump(exclude_unset=True)
    )


@router.delete("/{snapshot_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_snapshot(
    snapshot_id: int, user: CurrentUser, service: BalanceSnapshots
):
    await service.delete(user.id, snapshot_id)
