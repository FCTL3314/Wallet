from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.container import ExpenseCategories
from app.core.dependencies import get_current_user
from app.models import User
from app.schemas.expense_category import (
    AssignExpenseTag,
    ExpenseCategoryCreate,
    ExpenseCategoryResponse,
    ExpenseCategoryUpdate,
)

router = APIRouter(prefix="/expense-categories", tags=["expense-categories"])
CurrentUser = Annotated[User, Depends(get_current_user)]


@router.get("/", response_model=list[ExpenseCategoryResponse])
async def list_categories(user: CurrentUser, service: ExpenseCategories):
    return await service.list_for_user(user.id)


@router.post(
    "/", response_model=ExpenseCategoryResponse, status_code=status.HTTP_201_CREATED
)
async def create_category(
    body: ExpenseCategoryCreate, user: CurrentUser, service: ExpenseCategories
):
    return await service.create(user.id, user.base_currency_code, body.model_dump())


@router.post("/assign-tag", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
async def assign_tag(
    body: AssignExpenseTag, user: CurrentUser, service: ExpenseCategories
) -> None:
    await service.assign_tag(user.id, body.category_ids, body.tag)


@router.put("/{category_id}", response_model=ExpenseCategoryResponse)
async def update_category(
    category_id: int,
    body: ExpenseCategoryUpdate,
    user: CurrentUser,
    service: ExpenseCategories,
):
    return await service.update(
        user.id, category_id, body.model_dump(exclude_unset=True)
    )


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: int, user: CurrentUser, service: ExpenseCategories
):
    await service.delete(user.id, category_id)
