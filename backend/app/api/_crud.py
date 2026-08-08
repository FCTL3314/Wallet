from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.infrastructure.db.repositories.owned import OwnedResourceRepository
from app.models import User


def build_crud_router(
    model: type[Any],
    create_schema: type[BaseModel],
    update_schema: type[BaseModel],
    response_schema: type[BaseModel],
    prefix: str,
    tags: list[str],
    resource_name: str,
    id_param: str,
) -> APIRouter:
    router = APIRouter(prefix=prefix, tags=tags)

    def repository(db: AsyncSession = Depends(get_db)) -> OwnedResourceRepository:
        return OwnedResourceRepository(db, model, resource_name)

    Repo = Annotated[OwnedResourceRepository, Depends(repository)]
    CurrentUser = Annotated[User, Depends(get_current_user)]

    @router.get("/", response_model=list[response_schema])
    async def list_resources(user: CurrentUser, repo: Repo):
        return await repo.list_for_user(user.id)

    @router.post(
        "/", response_model=response_schema, status_code=status.HTTP_201_CREATED
    )
    async def create_resource(body: create_schema, user: CurrentUser, repo: Repo):
        return await repo.create(user.id, body.model_dump())

    @router.put(f"/{{{id_param}}}", response_model=response_schema)
    async def update_resource(
        request: Request, body: update_schema, user: CurrentUser, repo: Repo
    ):
        return await repo.update(
            user.id,
            int(request.path_params[id_param]),
            body.model_dump(exclude_unset=True),
        )

    @router.delete(f"/{{{id_param}}}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete_resource(request: Request, user: CurrentUser, repo: Repo):
        await repo.delete(user.id, int(request.path_params[id_param]))

    return router
