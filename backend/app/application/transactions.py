from typing import Any, Protocol

from app.domain.errors import NotFound
from app.domain.transactions import (
    AccountCurrency,
    SortSpec,
    TransactionType,
    ensure_currency_matches,
    ensure_recordable,
)


class CurrencyTotalRow(Protocol):
    currency_id: int
    currency_code: str
    total_amount: Any
    matched_count: int


class TransactionStore[FiltersT](Protocol):
    async def account_currency(
        self, user_id: int, account_id: int
    ) -> AccountCurrency | None: ...

    async def owns_income_source(self, user_id: int, source_id: int) -> bool: ...

    async def owns_expense_category(self, user_id: int, category_id: int) -> bool: ...

    async def get(self, user_id: int, transaction_id: int) -> Any: ...

    async def list_for_user(
        self, user_id: int, filters: FiltersT, sort: SortSpec, limit: int, offset: int
    ) -> list[Any]: ...

    async def totals_by_currency(
        self, user_id: int, filters: FiltersT
    ) -> list[CurrencyTotalRow]: ...

    async def add(self, transaction: Any) -> Any: ...

    async def save(self, transaction: Any) -> Any: ...

    async def delete(self, transaction: Any) -> None: ...


class TransactionService[FiltersT]:
    def __init__(self, store: TransactionStore[FiltersT], model: type) -> None:
        self._store = store
        self._model = model

    async def _validate_links(
        self,
        user_id: int,
        income_source_id: int | None,
        expense_category_id: int | None,
    ) -> None:
        if income_source_id is not None and not await self._store.owns_income_source(
            user_id, income_source_id
        ):
            raise NotFound("income_source")
        if (
            expense_category_id is not None
            and not await self._store.owns_expense_category(
                user_id, expense_category_id
            )
        ):
            raise NotFound("expense_category")

    async def _validate_currency(
        self, user_id: int, account_id: int, currency_id: int
    ) -> None:
        account = await self._store.account_currency(user_id, account_id)
        if account is None:
            raise NotFound("storage_account")
        ensure_currency_matches(account, currency_id)

    async def create(self, user_id: int, data: dict[str, Any]) -> Any:
        ensure_recordable(data.get("type"))
        await self._validate_links(
            user_id, data.get("income_source_id"), data.get("expense_category_id")
        )
        await self._validate_currency(
            user_id, data["storage_account_id"], data["currency_id"]
        )
        return await self._store.add(self._model(**data, user_id=user_id))

    async def update(
        self, user_id: int, transaction_id: int, changes: dict[str, Any]
    ) -> Any:
        ensure_recordable(changes.get("type"))
        transaction = await self._store.get(user_id, transaction_id)

        await self._validate_links(
            user_id, changes.get("income_source_id"), changes.get("expense_category_id")
        )
        await self._validate_currency(
            user_id,
            changes.get("storage_account_id", transaction.storage_account_id),
            changes.get("currency_id", transaction.currency_id),
        )

        for field, value in changes.items():
            setattr(transaction, field, value)
        return await self._store.save(transaction)

    async def delete(self, user_id: int, transaction_id: int) -> None:
        await self._store.delete(await self._store.get(user_id, transaction_id))

    async def list_for_user(
        self,
        user_id: int,
        filters: FiltersT,
        sort_by: str | None,
        sort_order: str | None,
        limit: int,
        offset: int,
    ) -> list[Any]:
        return await self._store.list_for_user(
            user_id, filters, SortSpec.parse(sort_by, sort_order), limit, offset
        )

    async def summary(self, user_id: int, filters: FiltersT) -> dict[str, Any]:
        rows = await self._store.totals_by_currency(user_id, filters)
        return {
            "count": sum(row.matched_count for row in rows),
            "totals": [
                {
                    "currency_id": row.currency_id,
                    "currency_code": row.currency_code,
                    "amount": float(row.total_amount),
                }
                for row in rows
            ],
        }


__all__ = ["TransactionService", "TransactionStore", "TransactionType"]
