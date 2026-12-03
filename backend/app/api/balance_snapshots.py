from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.container import BalanceSnapshots, Converters, Reconciliation
from app.application.snapshots import ReconciliationBalance
from app.core.dependencies import get_current_user
from app.models import User
from app.schemas.balance_snapshot import (
    BalanceSnapshotCreate,
    BalanceSnapshotResponse,
    BalanceSnapshotUpdate,
    ReconciliationResponse,
    ReconciliationWrite,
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


@router.get("/reconciliation", response_model=ReconciliationResponse | None)
async def review_balances(
    user: CurrentUser,
    review: Reconciliation,
    converters: Converters,
    selected_date: Annotated[date | None, Query(alias="date")] = None,
    previous_date: date | None = None,
    convert_to: str | None = None,
):
    target = user.base_currency_code
    if convert_to is not None:
        target = await converters.resolve_target(user.id, target, convert_to, None)
    return await review.execute(user.id, selected_date, target, previous_date)


@router.put("/reconciliation", response_model=ReconciliationResponse)
async def reconcile_balances(
    body: ReconciliationWrite,
    user: CurrentUser,
    service: BalanceSnapshots,
    review: Reconciliation,
):
    balances = [ReconciliationBalance(**item.model_dump()) for item in body.accounts]
    await service.reconcile(user.id, body.date, balances)
    return await review.execute(user.id, body.date, user.base_currency_code)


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
