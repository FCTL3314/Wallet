import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.domain.expenses import budget_currency
from app.domain.transactions import TransactionType
from app.models import (
    BalanceSnapshot,
    Currency,
    ExpenseCategory,
    IncomeSource,
    StorageAccount,
    StorageLocation,
    Transaction,
    User,
)
from wallet_sdk.db.models import CurrencyCatalog
from wallet_sdk.db.models import ExchangeRate

logger = logging.getLogger(__name__)

FIXTURES_ROOT = Path(__file__).resolve().parents[3] / "fixtures"


class FixtureError(RuntimeError): ...


@dataclass
class FixtureContext:
    user: User | None = None
    catalog: dict[str, CurrencyCatalog] = field(default_factory=dict)
    currencies: dict[str, Currency] = field(default_factory=dict)
    locations: dict[str, StorageLocation] = field(default_factory=dict)
    accounts: dict[tuple[str, str], StorageAccount] = field(default_factory=dict)
    sources: dict[str, IncomeSource] = field(default_factory=dict)

    def require_user(self) -> User:
        if self.user is None:
            raise FixtureError(
                "No user has been loaded yet — a user fixture must sort before "
                "any fixture that belongs to one."
            )
        return self.user

    def require_account(self, key: Any) -> StorageAccount:
        pair = (key[0], key[1]) if isinstance(key, list | tuple) else key
        account = self.accounts.get(pair)
        if account is None:
            raise FixtureError(f"Unknown storage account {pair!r}")
        return account


Loader = Callable[[AsyncSession, FixtureContext, list[dict]], Awaitable[int]]


async def _first(db: AsyncSession, stmt) -> Any:
    return (await db.execute(stmt)).scalar_one_or_none()


async def load_currency_catalog(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    created = 0
    for record in records:
        entry = await _first(
            db, select(CurrencyCatalog).where(CurrencyCatalog.code == record["code"])
        )
        if entry is None:
            entry = CurrencyCatalog(**record)
            db.add(entry)
            await db.flush()
            created += 1
        ctx.catalog[entry.code] = entry
    return created


async def load_exchange_rates(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    today = date.today()
    created = 0
    for record in records:
        exists = await _first(
            db,
            select(ExchangeRate).where(
                ExchangeRate.from_code == record["from"],
                ExchangeRate.to_code == record["to"],
                ExchangeRate.valid_date == today,
            ),
        )
        if exists is None:
            db.add(
                ExchangeRate(
                    from_code=record["from"],
                    to_code=record["to"],
                    rate=Decimal(record["rate"]),
                    valid_date=today,
                    source="fixture",
                )
            )
            created += 1
    await db.flush()
    return created


async def load_users(db: AsyncSession, ctx: FixtureContext, records: list[dict]) -> int:
    created = 0
    for record in records:
        user = await _first(db, select(User).where(User.email == record["email"]))
        if user is None:
            user = User(
                email=record["email"],
                password_hash=hash_password(record["password"]),
                base_currency_code=record.get("base_currency_code", "USD"),
            )
            db.add(user)
            await db.flush()
            created += 1
        if record.get("owner", False) or ctx.user is None:
            ctx.user = user
    return created


async def load_currencies(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    user = ctx.require_user()
    created = 0
    for record in records:
        code = record["code"]
        currency = await _first(
            db,
            select(Currency).where(Currency.user_id == user.id, Currency.code == code),
        )
        if currency is None:
            catalog_entry = ctx.catalog.get(code)
            currency = Currency(
                user_id=user.id,
                code=code,
                symbol=record["symbol"],
                name=catalog_entry.name if catalog_entry else record.get("name"),
                catalog_id=catalog_entry.id if catalog_entry else None,
            )
            db.add(currency)
            await db.flush()
            created += 1
        ctx.currencies[code] = currency
    return created


async def load_storage_locations(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    user = ctx.require_user()
    created = 0
    for record in records:
        name = record["name"]
        location = await _first(
            db,
            select(StorageLocation).where(
                StorageLocation.user_id == user.id, StorageLocation.name == name
            ),
        )
        if location is None:
            location = StorageLocation(user_id=user.id, name=name)
            db.add(location)
            await db.flush()
            created += 1
        ctx.locations[name] = location
    return created


async def load_storage_accounts(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    user = ctx.require_user()
    created = 0
    for record in records:
        location_name, currency_code = record["location"], record["currency"]
        location = ctx.locations.get(location_name)
        currency = ctx.currencies.get(currency_code)
        if location is None or currency is None:
            raise FixtureError(
                f"Storage account references unknown "
                f"location={location_name!r} or currency={currency_code!r}"
            )

        account = await _first(
            db,
            select(StorageAccount).where(
                StorageAccount.user_id == user.id,
                StorageAccount.storage_location_id == location.id,
                StorageAccount.currency_id == currency.id,
            ),
        )
        if account is None:
            account = StorageAccount(
                user_id=user.id,
                storage_location_id=location.id,
                currency_id=currency.id,
            )
            db.add(account)
            await db.flush()
            created += 1
        ctx.accounts[(location_name, currency_code)] = account
    return created


async def load_income_sources(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    user = ctx.require_user()
    created = 0
    for record in records:
        name = record["name"]
        source = await _first(
            db,
            select(IncomeSource).where(
                IncomeSource.user_id == user.id, IncomeSource.name == name
            ),
        )
        if source is None:
            source = IncomeSource(user_id=user.id, name=name)
            db.add(source)
            await db.flush()
            created += 1
        ctx.sources[name] = source
    return created


async def load_expense_categories(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    user = ctx.require_user()
    created = 0
    for record in records:
        name = record["name"]
        exists = await _first(
            db,
            select(ExpenseCategory).where(
                ExpenseCategory.user_id == user.id, ExpenseCategory.name == name
            ),
        )
        if exists is None:
            db.add(
                ExpenseCategory(
                    user_id=user.id,
                    name=name,
                    budgeted_amount=Decimal(record["budgeted_amount"]),
                    currency_code=budget_currency(
                        list(ctx.currencies),
                        user.base_currency_code,
                        record.get("currency"),
                    ),
                    tags=record.get("tags", []),
                )
            )
            created += 1
    await db.flush()
    return created


async def load_transactions(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    user = ctx.require_user()
    if await _first(
        db, select(Transaction.id).where(Transaction.user_id == user.id).limit(1)
    ):
        return 0

    for record in records:
        source = ctx.sources.get(record["source"])
        if source is None:
            raise FixtureError(f"Unknown income source {record['source']!r}")
        db.add(
            Transaction(
                user_id=user.id,
                type=TransactionType.income,
                date=date.fromisoformat(record["date"]),
                amount=Decimal(record["amount"]),
                description=record.get("description"),
                currency_id=ctx.currencies[record["currency"]].id,
                storage_account_id=ctx.require_account(record["account"]).id,
                income_source_id=source.id,
            )
        )
    await db.flush()
    return len(records)


async def load_balance_snapshots(
    db: AsyncSession, ctx: FixtureContext, records: list[dict]
) -> int:
    user = ctx.require_user()
    if await _first(
        db,
        select(BalanceSnapshot.id).where(BalanceSnapshot.user_id == user.id).limit(1),
    ):
        return 0

    for record in records:
        db.add(
            BalanceSnapshot(
                user_id=user.id,
                storage_account_id=ctx.require_account(record["account"]).id,
                date=date.fromisoformat(record["date"]),
                amount=Decimal(record["amount"]),
            )
        )
    await db.flush()
    return len(records)


LOADERS: dict[str, Loader] = {
    "currency_catalog": load_currency_catalog,
    "exchange_rate": load_exchange_rates,
    "user": load_users,
    "currency": load_currencies,
    "storage_location": load_storage_locations,
    "storage_account": load_storage_accounts,
    "income_source": load_income_sources,
    "expense_category": load_expense_categories,
    "transaction": load_transactions,
    "balance_snapshot": load_balance_snapshots,
}


def fixture_files(fixture_set: str, root: Path = FIXTURES_ROOT) -> list[Path]:
    directory = root / fixture_set
    if not directory.is_dir():
        return []
    return sorted(directory.glob("*.json"))


def read_fixture(path: Path) -> tuple[str, list[dict]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FixtureError(f"{path.name} is not valid JSON: {exc}") from exc

    model = payload.get("model")
    records = payload.get("records")
    if not isinstance(model, str) or not isinstance(records, list):
        raise FixtureError(
            f"{path.name} must be an object with a 'model' string and a 'records' list"
        )
    if model not in LOADERS:
        raise FixtureError(
            f"{path.name} declares unknown model {model!r}. "
            f"Known models: {', '.join(sorted(LOADERS))}"
        )
    return model, records


async def load_fixture_set(
    db: AsyncSession, fixture_set: str = "dev", root: Path = FIXTURES_ROOT
) -> dict[str, int]:
    files = fixture_files(fixture_set, root)
    if not files:
        logger.info("No fixtures found for set %r", fixture_set)
        return {}

    ctx = FixtureContext()
    created: dict[str, int] = {}

    for path in files:
        model, records = read_fixture(path)
        count = await LOADERS[model](db, ctx, records)
        if count:
            created[model] = created.get(model, 0) + count

    await db.commit()
    return created
