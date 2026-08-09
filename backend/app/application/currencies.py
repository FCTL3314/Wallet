from typing import Any, Protocol

from app.domain.currencies import CatalogEntry, CurrencyDraft, detaches_from_catalog
from app.domain.errors import NotFound


class CurrencyStore(Protocol):
    async def list_for_user(self, user_id: int) -> list[Any]: ...
    async def get(self, user_id: int, currency_id: int) -> Any: ...
    async def catalog_entry(self, catalog_id: int) -> CatalogEntry | None: ...
    async def create(self, user_id: int, data: dict[str, Any]) -> Any: ...
    async def save(self, currency: Any) -> Any: ...
    async def delete(self, user_id: int, currency_id: int) -> None: ...
    async def search_catalog(self, search: str | None, limit: int) -> list[Any]: ...
    async def codes_with_fresh_rates(self, codes: list[str]) -> set[str]: ...


class CurrencyService:
    def __init__(self, store: CurrencyStore) -> None:
        self._store = store

    async def list_for_user(self, user_id: int) -> list[Any]:
        return await self._store.list_for_user(user_id)

    async def create(
        self,
        user_id: int,
        catalog_id: int | None,
        code: str | None,
        symbol: str | None,
        name: str | None,
    ) -> Any:
        if catalog_id is not None:
            entry = await self._store.catalog_entry(catalog_id)
            if entry is None:
                raise NotFound("currency_catalog")
            draft = CurrencyDraft.from_catalog(entry)
        else:
            draft = CurrencyDraft.custom(code, symbol, name)

        return await self._store.create(user_id, draft.as_dict())

    async def update(
        self, user_id: int, currency_id: int, changes: dict[str, Any]
    ) -> Any:
        currency = await self._store.get(user_id, currency_id)

        if detaches_from_catalog(currency.catalog_id, changes):
            currency.catalog_id = None
        for field, value in changes.items():
            setattr(currency, field, value)

        return await self._store.save(currency)

    async def delete(self, user_id: int, currency_id: int) -> None:
        await self._store.delete(user_id, currency_id)

    async def browse_catalog(
        self, search: str | None, limit: int
    ) -> list[dict[str, Any]]:
        entries = await self._store.search_catalog(search, limit)
        priceable = await self._store.codes_with_fresh_rates(
            [entry.code for entry in entries]
        )

        return [
            {
                "id": entry.id,
                "code": entry.code,
                "symbol": entry.symbol,
                "name": entry.name,
                "currency_type": entry.currency_type,
                "has_rates": entry.code in priceable,
            }
            for entry in entries
        ]
