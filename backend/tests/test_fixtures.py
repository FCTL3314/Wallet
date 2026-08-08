import json
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.infrastructure.fixtures.loader import (
    LOADERS,
    FixtureError,
    fixture_files,
    load_fixture_set,
    read_fixture,
)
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

DEV_FILES = fixture_files("dev")


def test_the_dev_set_exists() -> None:
    assert DEV_FILES, "no dev fixture files found"


@pytest.mark.parametrize("path", DEV_FILES, ids=lambda p: p.name)
def test_every_file_declares_a_known_model(path) -> None:
    model, records = read_fixture(path)

    assert model in LOADERS
    assert records, f"{path.name} declares no records"


@pytest.mark.parametrize("path", DEV_FILES, ids=lambda p: p.name)
def test_files_are_ordered_by_a_numeric_prefix(path) -> None:
    assert path.name[:2].isdigit(), f"{path.name} needs a numeric prefix"


def test_an_unknown_model_is_rejected(tmp_path) -> None:
    bad = tmp_path / "01_bad.json"
    bad.write_text(json.dumps({"model": "nonsense", "records": []}))

    with pytest.raises(FixtureError, match="unknown model"):
        read_fixture(bad)


def test_a_malformed_file_is_rejected(tmp_path) -> None:
    bad = tmp_path / "01_bad.json"
    bad.write_text('{"records": []}')

    with pytest.raises(FixtureError, match="must be an object"):
        read_fixture(bad)


def test_a_missing_set_loads_nothing(tmp_path) -> None:
    assert fixture_files("does-not-exist", root=tmp_path) == []


async def count(db, model) -> int:
    return await db.scalar(select(func.count()).select_from(model))


class TestLoadingTheDevSet:
    async def test_it_creates_a_usable_dataset(self, db_session) -> None:
        created = await load_fixture_set(db_session, "dev")

        assert created["user"] == 1
        assert await count(db_session, StorageLocation) == 3
        assert await count(db_session, StorageAccount) == 4
        assert await count(db_session, IncomeSource) == 3
        assert await count(db_session, ExpenseCategory) == 8
        assert await count(db_session, Transaction) == 15
        assert await count(db_session, BalanceSnapshot) == 28

    async def test_loading_twice_creates_nothing_the_second_time(
        self, db_session
    ) -> None:
        await load_fixture_set(db_session, "dev")
        before = await count(db_session, Transaction)

        second = await load_fixture_set(db_session, "dev")

        assert second == {}
        assert await count(db_session, Transaction) == before

    async def test_the_seeded_user_can_be_identified(self, db_session) -> None:
        await load_fixture_set(db_session, "dev")

        user = await db_session.scalar(
            select(User).where(User.email == "admin@admin.com")
        )
        assert user is not None
        assert user.password_hash and user.password_hash != "admin"
        assert user.base_currency_code == "USD"

    async def test_money_keeps_its_precision(self, db_session) -> None:
        await load_fixture_set(db_session, "dev")

        housing = await db_session.scalar(
            select(ExpenseCategory).where(ExpenseCategory.name == "Housing")
        )
        assert housing.budgeted_amount == Decimal("1500.00")

    async def test_accounts_link_the_right_location_and_currency(
        self, db_session
    ) -> None:
        await load_fixture_set(db_session, "dev")

        eur = await db_session.scalar(select(Currency).where(Currency.code == "EUR"))
        chase = await db_session.scalar(
            select(StorageLocation).where(StorageLocation.name == "Chase Bank")
        )
        account = await db_session.scalar(
            select(StorageAccount).where(
                StorageAccount.currency_id == eur.id,
                StorageAccount.storage_location_id == chase.id,
            )
        )
        assert account is not None

    async def test_currencies_are_linked_to_their_catalog_entry(
        self, db_session
    ) -> None:
        await load_fixture_set(db_session, "dev")

        usd = await db_session.scalar(select(Currency).where(Currency.code == "USD"))
        assert usd.catalog_id is not None
        assert usd.name == "US Dollar"
