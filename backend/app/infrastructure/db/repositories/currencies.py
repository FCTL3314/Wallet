from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db_helpers import get_or_404
from app.domain.currencies import CatalogEntry
from app.domain.errors import Conflict
from app.models import Currency, ExpenseCategory
from wallet_sdk.db.models import CurrencyCatalog
from wallet_sdk.db.models import ExchangeRate


class SqlCurrencyRepository:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    async def list_for_user(self, user_id: int) -> list[Currency]:
        result = await self._db.execute(
            select(Currency).where(Currency.user_id == user_id).order_by(Currency.id)
        )
        return list(result.scalars().all())

    async def codes(self, user_id: int) -> list[str]:
        result = await self._db.execute(
            select(Currency.code)
            .where(Currency.user_id == user_id)
            .order_by(Currency.id)
        )
        return list(result.scalars())

    async def get(self, user_id: int, currency_id: int) -> Currency:
        return await get_or_404(self._db, Currency, currency_id, user_id, "currency")

    async def catalog_entry(self, catalog_id: int) -> CatalogEntry | None:
        result = await self._db.execute(
            select(CurrencyCatalog).where(CurrencyCatalog.id == catalog_id)
        )
        entry = result.scalar_one_or_none()
        if entry is None:
            return None
        return CatalogEntry(
            id=entry.id, code=entry.code, symbol=entry.symbol, name=entry.name
        )

    async def create(self, user_id: int, data: dict) -> Currency:
        currency = Currency(**data, user_id=user_id)
        self._db.add(currency)
        await self._db.flush()
        await self._db.refresh(currency)
        return currency

    async def save(self, currency: Currency) -> Currency:
        await self._db.flush()
        await self._db.refresh(currency)
        return currency

    async def delete(self, user_id: int, currency_id: int) -> None:
        currency = await self.get(user_id, currency_id)
        used_in_budget = await self._db.scalar(
            select(ExpenseCategory.id)
            .where(
                ExpenseCategory.user_id == user_id,
                ExpenseCategory.currency_code == currency.code,
            )
            .limit(1)
        )
        if used_in_budget is not None:
            raise Conflict(
                "Change the currency of the budget categories using it before deleting this currency"
            )
        await self._db.delete(currency)

    async def search_catalog(
        self, search: str | None, limit: int
    ) -> list[CurrencyCatalog]:
        q = select(CurrencyCatalog).where(CurrencyCatalog.is_active.is_(True))
        if search:
            term = search.strip().upper()
            q = q.where(
                CurrencyCatalog.code.like(f"{term}%")
                | CurrencyCatalog.name.ilike(f"%{search.strip()}%")
            )
        q = q.order_by(CurrencyCatalog.currency_type, CurrencyCatalog.code).limit(limit)
        result = await self._db.execute(q)
        return list(result.scalars().all())

    async def codes_with_fresh_rates(self, codes: list[str]) -> set[str]:
        if not codes:
            return set()

        fresh_since = date.today() - timedelta(
            days=settings.EXCHANGE_RATE_STALENESS_DAYS
        )
        result = await self._db.execute(
            select(ExchangeRate.from_code)
            .where(
                ExchangeRate.from_code.in_(codes),
                ExchangeRate.valid_date >= fresh_since,
            )
            .distinct()
        )
        return set(result.scalars())
