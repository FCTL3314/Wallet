from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.container import Transactions
from app.core.dependencies import get_current_user
from app.domain.transactions import TransactionType
from app.infrastructure.db.repositories.transactions import TransactionFilters
from app.models import User
from app.schemas.transaction import (
    TransactionCreate,
    TransactionResponse,
    TransactionSummaryResponse,
    TransactionUpdate,
)

router = APIRouter(prefix="/transactions", tags=["transactions"])

CurrentUser = Annotated[User, Depends(get_current_user)]


def transaction_filters(
    tx_type: Annotated[TransactionType | None, Query(alias="type")] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    income_source_id: int | None = None,
    expense_category_id: int | None = None,
    storage_account_id: int | None = None,
) -> TransactionFilters:
    return TransactionFilters(
        tx_type=tx_type,
        date_from=date_from,
        date_to=date_to,
        income_source_id=income_source_id,
        expense_category_id=expense_category_id,
        storage_account_id=storage_account_id,
    )


Filters = Annotated[TransactionFilters, Depends(transaction_filters)]


@router.get("/", response_model=list[TransactionResponse])
async def list_transactions(
    user: CurrentUser,
    service: Transactions,
    filters: Filters,
    sort_by: str | None = None,
    sort_order: str | None = None,
    limit: Annotated[int, Query(le=1000)] = 100,
    offset: int = 0,
):
    return await service.list_for_user(
        user.id, filters, sort_by, sort_order, limit, offset
    )


@router.get("/summary", response_model=TransactionSummaryResponse)
async def transactions_summary(
    user: CurrentUser, service: Transactions, filters: Filters
):
    return await service.summary(user.id, filters)


@router.post(
    "/", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED
)
async def create_transaction(
    body: TransactionCreate, user: CurrentUser, service: Transactions
):
    return await service.create(user.id, body.model_dump())


@router.put("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(
    transaction_id: int,
    body: TransactionUpdate,
    user: CurrentUser,
    service: Transactions,
):
    return await service.update(
        user.id, transaction_id, body.model_dump(exclude_unset=True)
    )


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_transaction(
    transaction_id: int, user: CurrentUser, service: Transactions
):
    await service.delete(user.id, transaction_id)
