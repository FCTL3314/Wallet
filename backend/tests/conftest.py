import os
import subprocess
import sys
from collections.abc import AsyncGenerator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    Currency,
    ExpenseCategory,
    IncomeSource,
    StorageAccount,
    StorageLocation,
    User,
)
from wallet_sdk.db.models import CurrencyCatalog
from wallet_sdk.db.models import ExchangeRate
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

settings.DEV_MODE = True
settings.COOKIE_SECURE = False

TEST_DB_NAME = "wallet_test"
_base_url = settings.DATABASE_URL.rsplit("/", 1)[0]
TEST_DB_URL = f"{_base_url}/{TEST_DB_NAME}"


@pytest.fixture(scope="session")
async def setup_test_db():
    admin_engine = create_async_engine(
        _base_url + "/postgres", isolation_level="AUTOCOMMIT"
    )
    async with admin_engine.connect() as conn:
        await conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB_NAME}"))
        await conn.execute(text(f"CREATE DATABASE {TEST_DB_NAME}"))
    await admin_engine.dispose()

    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=Path(__file__).resolve().parents[1],
        env={**os.environ, "DATABASE_URL": TEST_DB_URL},
        check=True,
    )

    yield

    admin_engine = create_async_engine(
        _base_url + "/postgres", isolation_level="AUTOCOMMIT"
    )
    async with admin_engine.connect() as conn:
        await conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB_NAME}"))
    await admin_engine.dispose()


@pytest.fixture()
async def _test_engine(setup_test_db):
    engine = create_async_engine(TEST_DB_URL)
    yield engine
    await engine.dispose()


@pytest.fixture()
async def db_session(_test_engine) -> AsyncGenerator[AsyncSession, None]:
    conn = await _test_engine.connect()
    txn = await conn.begin()
    session_factory = async_sessionmaker(
        bind=conn, class_=AsyncSession, expire_on_commit=False
    )
    session = session_factory()

    yield session

    await session.close()
    await txn.rollback()
    await conn.close()


@pytest.fixture()
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture()
async def test_user(db_session: AsyncSession) -> User:
    user = User(email="test@wallet.app", password_hash=hash_password("Test1234"))
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture()
async def auth_client(client: AsyncClient, test_user: User) -> AsyncClient:
    token = create_access_token(test_user.id)
    client.cookies.set("access_token", token)
    return client


@pytest.fixture()
async def other_user(db_session: AsyncSession) -> User:
    user = User(email="other@wallet.app", password_hash=hash_password("Other1234"))
    db_session.add(user)
    await db_session.flush()
    return user


@pytest.fixture()
async def other_auth_client(
    client: AsyncClient, other_user: User, db_session: AsyncSession
) -> AsyncGenerator[AsyncClient, None]:
    async def _override() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override
    transport = ASGITransport(app=app)
    token = create_access_token(other_user.id)
    async with AsyncClient(
        transport=transport,
        base_url="http://test",
        cookies={"access_token": token},
    ) as ac:
        yield ac


@pytest.fixture()
async def catalog_usd(db_session: AsyncSession) -> CurrencyCatalog:
    entry = CurrencyCatalog(
        code="USD",
        symbol="$",
        name="US Dollar",
        currency_type="fiat",
        is_active=True,
    )
    db_session.add(entry)
    await db_session.flush()
    return entry


_SEED_RATES = [
    ("EUR", "USD", Decimal("1.085000000000")),
    ("GBP", "USD", Decimal("1.270000000000")),
]


@pytest.fixture()
async def exchange_rates(db_session: AsyncSession) -> list[ExchangeRate]:
    today = date.today()
    rates = []
    for from_code, to_code, rate in _SEED_RATES:
        obj = ExchangeRate(
            from_code=from_code,
            to_code=to_code,
            rate=rate,
            valid_date=today,
            source="test",
        )
        db_session.add(obj)
        rates.append(obj)
    await db_session.flush()
    return rates


@pytest.fixture()
async def ref_data(db_session: AsyncSession, test_user: User) -> dict:
    currency = Currency(code="USD", symbol="$", user_id=test_user.id)
    db_session.add(currency)
    await db_session.flush()

    location = StorageLocation(name="Bank", user_id=test_user.id)
    db_session.add(location)
    await db_session.flush()

    account = StorageAccount(
        storage_location_id=location.id,
        currency_id=currency.id,
        user_id=test_user.id,
    )
    db_session.add(account)
    await db_session.flush()

    income_source = IncomeSource(name="Salary", user_id=test_user.id)
    db_session.add(income_source)
    await db_session.flush()

    expense_category = ExpenseCategory(
        name="Food",
        budgeted_amount=Decimal("500.00"),
        currency_code=currency.code,
        user_id=test_user.id,
    )
    db_session.add(expense_category)
    await db_session.flush()

    return {
        "currency": currency,
        "location": location,
        "account": account,
        "income_source": income_source,
        "expense_category": expense_category,
    }
