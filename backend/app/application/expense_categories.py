from typing import Protocol

from app.application.ports import CurrencyRepository
from app.domain.expenses import budget_currency, normalized_tags


class ExpenseCategoryStore[CategoryT](Protocol):
    async def list_for_user(self, user_id: int) -> list[CategoryT]: ...
    async def create(self, user_id: int, data: dict) -> CategoryT: ...
    async def update(
        self, user_id: int, resource_id: int, changes: dict
    ) -> CategoryT: ...
    async def delete(self, user_id: int, resource_id: int) -> None: ...
    async def assign_tag(
        self, user_id: int, category_ids: set[int], tag: str
    ) -> None: ...


class ExpenseCategoryService[CategoryT]:
    def __init__(
        self, store: ExpenseCategoryStore[CategoryT], currencies: CurrencyRepository
    ) -> None:
        self._store = store
        self._currencies = currencies

    async def list_for_user(self, user_id: int) -> list[CategoryT]:
        return await self._store.list_for_user(user_id)

    async def create(
        self, user_id: int, preferred: str | None, data: dict
    ) -> CategoryT:
        codes = await self._currencies.codes(user_id)
        currency = budget_currency(codes, preferred, data.get("currency_code"))
        return await self._store.create(
            user_id,
            {**data, "currency_code": currency, "tags": normalized_tags(data["tags"])},
        )

    async def update(self, user_id: int, category_id: int, changes: dict) -> CategoryT:
        if "currency_code" in changes:
            codes = await self._currencies.codes(user_id)
            budget_currency(codes, None, changes["currency_code"])
        if "tags" in changes:
            changes = {**changes, "tags": normalized_tags(changes["tags"])}
        return await self._store.update(user_id, category_id, changes)

    async def delete(self, user_id: int, category_id: int) -> None:
        await self._store.delete(user_id, category_id)

    async def assign_tag(self, user_id: int, category_ids: set[int], tag: str) -> None:
        await self._store.assign_tag(user_id, category_ids, tag)
