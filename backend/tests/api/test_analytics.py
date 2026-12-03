from calendar import monthrange
from datetime import date
from decimal import Decimal

from app.models import BalanceSnapshot, Transaction
from sqlalchemy import text
from wallet_sdk.enums import TransactionType


async def _seed_transactions(db_session, user, ref_data):
    account = ref_data["account"]
    currency = ref_data["currency"]
    income_source = ref_data["income_source"]

    txns = [
        Transaction(
            user_id=user.id,
            type=TransactionType.income,
            date=date(2025, 1, 15),
            amount=Decimal("3000.00"),
            currency_id=currency.id,
            storage_account_id=account.id,
            income_source_id=income_source.id,
        ),
        Transaction(
            user_id=user.id,
            type=TransactionType.income,
            date=date(2025, 2, 15),
            amount=Decimal("3200.00"),
            currency_id=currency.id,
            storage_account_id=account.id,
            income_source_id=income_source.id,
        ),
    ]
    for t in txns:
        db_session.add(t)
    await db_session.flush()
    return txns


async def test_summary_empty_period(auth_client, test_user, ref_data):
    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2099-01-01",
            "date_to": "2099-03-31",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    periods = data["periods"]
    assert len(periods) == 3
    assert all(float(row["income"]) == 0.0 for row in periods)
    assert all(float(row["profit"]) == 0.0 for row in periods)


async def test_summary_with_transactions(auth_client, test_user, ref_data, db_session):
    await db_session.execute(text("SET LOCAL TIME ZONE 'Europe/Minsk'"))
    account = ref_data["account"]
    currency = ref_data["currency"]
    income_source = ref_data["income_source"]

    db_session.add_all(
        [
            Transaction(
                user_id=test_user.id,
                type=TransactionType.income,
                date=date(2025, 1, 15),
                amount=Decimal("3000.00"),
                currency_id=currency.id,
                storage_account_id=account.id,
                income_source_id=income_source.id,
            ),
            Transaction(
                user_id=test_user.id,
                type=TransactionType.income,
                date=date(2025, 2, 15),
                amount=Decimal("3200.00"),
                currency_id=currency.id,
                storage_account_id=account.id,
                income_source_id=income_source.id,
            ),
        ]
    )
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 31),
                amount=Decimal("2500.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 28),
                amount=Decimal("5100.00"),
            ),
        ]
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-02-28",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    periods = data["periods"]
    assert len(periods) == 2

    jan = periods[0]
    assert float(jan["income"]) == 3000.0
    assert float(jan["profit"]) == 0.0
    assert float(jan["opening_capital"]["USD"]) == 2500.0
    assert jan["is_bootstrap"] is True
    assert jan["is_measured"] is False
    assert float(jan["derived_expense"]) == 0.0

    feb = periods[1]
    assert float(feb["income"]) == 3200.0
    assert float(feb["profit"]) == 2600.0
    assert feb["is_bootstrap"] is False
    assert feb["is_measured"] is True
    assert float(feb["derived_expense"]) == 600.0

    assert float(feb["avg_income"]) == 3200.0
    assert float(feb["avg_profit"]) == 2600.0
    assert float(feb["avg_expense"]) == 600.0
    assert data["stats"]["accountable_period_count"] == 1


async def test_summary_income_only_no_snapshots(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    currency = ref_data["currency"]
    income_source = ref_data["income_source"]

    db_session.add(
        Transaction(
            user_id=test_user.id,
            type=TransactionType.income,
            date=date(2025, 3, 10),
            amount=Decimal("4000.00"),
            currency_id=currency.id,
            storage_account_id=account.id,
            income_source_id=income_source.id,
        )
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-03-01",
            "date_to": "2025-03-31",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    periods = data["periods"]
    assert len(periods) == 1
    row = periods[0]
    assert float(row["income"]) == 4000.0
    assert float(row["profit"]) == 0.0
    assert row["is_bootstrap"] is False
    assert row["is_measured"] is False
    assert float(row["derived_expense"]) == 0.0
    assert data["stats"]["accountable_period_count"] == 0


async def test_summary_with_balance_snapshots(
    auth_client, test_user, ref_data, db_session
):
    await _seed_transactions(db_session, test_user, ref_data)

    snap = BalanceSnapshot(
        user_id=test_user.id,
        storage_account_id=ref_data["account"].id,
        date=date(2025, 1, 31),
        amount=Decimal("10000.00"),
    )
    db_session.add(snap)
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-01-31",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    periods = data["periods"]
    assert len(periods) == 1
    assert "balances" in periods[0]
    assert float(periods[0]["balances"]["USD"]) == 10000.0


async def test_income_by_source(auth_client, test_user, ref_data, db_session):
    await _seed_transactions(db_session, test_user, ref_data)

    resp = await auth_client.get(
        "/api/analytics/income-by-source",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-02-28",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["periods"]) == 2
    for period in data["periods"]:
        assert "Salary" in period["sources"]
    assert float(data["total"]) == sum(float(p["total"]) for p in data["periods"])
    assert set(data["totals"]) == {"Salary"}


async def test_balance_by_storage(auth_client, test_user, ref_data, db_session):
    snap = BalanceSnapshot(
        user_id=test_user.id,
        storage_account_id=ref_data["account"].id,
        date=date(2025, 1, 31),
        amount=Decimal("5000.00"),
    )
    db_session.add(snap)
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/balance-by-storage",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-01-31",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    period = data[0]
    assert len(period["accounts"]) == 1
    assert period["accounts"][0]["currency"] == "USD"
    assert float(period["accounts"][0]["amount"]) == 5000.0


async def test_balance_by_storage_carries_unchanged_accounts_forward(
    auth_client, test_user, ref_data, db_session
):
    from app.models import Currency, StorageAccount

    eur = Currency(code="EUR", symbol="€", user_id=test_user.id)
    db_session.add(eur)
    await db_session.flush()

    eur_account = StorageAccount(
        storage_location_id=ref_data["location"].id,
        currency_id=eur.id,
        user_id=test_user.id,
    )
    db_session.add(eur_account)
    await db_session.flush()

    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=ref_data["account"].id,
                date=date(2025, 1, 31),
                amount=Decimal("7060.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=eur_account.id,
                date=date(2025, 1, 31),
                amount=Decimal("2000.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=eur_account.id,
                date=date(2025, 2, 28),
                amount=Decimal("2058.44"),
            ),
        ]
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/balance-by-storage",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-02-28",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2

    february = data[1]
    assert february["period"] == "2025-02-01"
    assert len(february["accounts"]) == 2
    assert float(february["totals"]["USD"]) == 7060.0
    assert float(february["totals"]["EUR"]) == 2058.44


async def test_expense_template(auth_client, test_user, ref_data, db_session):
    from app.models import ExpenseCategory

    tax_cat = ExpenseCategory(
        name="Tax",
        budgeted_amount=Decimal("200.00"),
        currency_code=ref_data["currency"].code,
        tags=["tax"],
        user_id=test_user.id,
    )
    db_session.add(tax_cat)
    await db_session.flush()

    resp = await auth_client.get("/api/analytics/expense-template")
    assert resp.status_code == 200
    data = resp.json()

    assert float(data["total"]) == 700.0
    assert float(data["without_tax"]) == 500.0
    assert len(data["items"]) == 2


async def test_balance_uses_latest_date_not_latest_insert(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]

    db_session.add(
        BalanceSnapshot(
            user_id=test_user.id,
            storage_account_id=account.id,
            date=date(2025, 6, 30),
            amount=Decimal("5000.00"),
        )
    )
    await db_session.flush()

    db_session.add(
        BalanceSnapshot(
            user_id=test_user.id,
            storage_account_id=account.id,
            date=date(2025, 1, 31),
            amount=Decimal("100.00"),
        )
    )
    await db_session.flush()

    resp = await auth_client.get("/api/analytics/balance-breakdown")
    assert resp.status_code == 200
    body = resp.json()
    rows = body["accounts"]
    assert len(rows) == 1
    assert rows[0]["latest_snapshot_date"] == "2025-06-30"
    assert float(rows[0]["latest_snapshot_amount"]) == 5000.0
    assert body["totals"] == {"USD": 5000.0}


async def test_summary_keeps_income_in_bootstrap_period(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]

    db_session.add(
        Transaction(
            user_id=test_user.id,
            type=TransactionType.income,
            date=date(2025, 1, 10),
            amount=Decimal("2500.00"),
            currency_id=ref_data["currency"].id,
            storage_account_id=account.id,
            income_source_id=ref_data["income_source"].id,
        )
    )
    db_session.add(
        BalanceSnapshot(
            user_id=test_user.id,
            storage_account_id=account.id,
            date=date(2025, 1, 31),
            amount=Decimal("9000.00"),
        )
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-01-31",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()

    row = data["periods"][0]
    assert row["is_bootstrap"] is True
    assert float(row["income"]) == 2500.0
    assert float(data["stats"]["total_income"]) == 2500.0
    assert float(data["stats"]["total_profit"]) == 0.0


async def _account_at_new_location(
    db_session, user, currency_id: int, location_name: str
):
    from app.models import StorageAccount, StorageLocation

    location = StorageLocation(name=location_name, user_id=user.id)
    db_session.add(location)
    await db_session.flush()
    account = StorageAccount(
        storage_location_id=location.id, currency_id=currency_id, user_id=user.id
    )
    db_session.add(account)
    await db_session.flush()
    return account


async def _new_currency_account(db_session, user, code: str, location_name: str):
    from app.models import Currency

    currency = Currency(code=code, symbol=code[0], user_id=user.id)
    db_session.add(currency)
    await db_session.flush()
    account = await _account_at_new_location(
        db_session, user, currency.id, location_name
    )
    return account, currency


async def test_summary_new_account_opening_balance_is_not_profit(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 31),
                amount=Decimal("1000.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 28),
                amount=Decimal("1200.00"),
            ),
        ]
    )
    second = await _account_at_new_location(
        db_session, test_user, ref_data["currency"].id, "Broker"
    )
    db_session.add(
        BalanceSnapshot(
            user_id=test_user.id,
            storage_account_id=second.id,
            date=date(2025, 2, 28),
            amount=Decimal("500000.00"),
        )
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-02-28",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    feb = resp.json()["periods"][1]

    assert float(feb["profit"]) == 200.0
    assert float(feb["balance_change"]["USD"]) == 200.0
    assert float(feb["opening_capital"]["USD"]) == 500000.0
    assert float(feb["balances"]["USD"]) == 501200.0


async def test_summary_unmeasured_period_excluded_from_averages(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 31),
                amount=Decimal("1000.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 28),
                amount=Decimal("3000.00"),
            ),
        ]
    )
    db_session.add(
        Transaction(
            user_id=test_user.id,
            type=TransactionType.income,
            date=date(2025, 3, 10),
            amount=Decimal("9999.00"),
            currency_id=ref_data["currency"].id,
            storage_account_id=account.id,
            income_source_id=ref_data["income_source"].id,
        )
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-03-31",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    march = data["periods"][2]

    assert march["is_measured"] is False
    assert float(march["derived_expense"]) == 0.0
    assert data["stats"]["accountable_period_count"] == 1
    assert float(march["avg_profit"]) == 2000.0
    assert float(march["income"]) == 9999.0
    assert float(data["stats"]["total_income"]) == 9999.0


async def test_summary_averages_share_one_denominator(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    amounts = [
        ("2025-01-31", "1000.00"),
        ("2025-02-28", "1500.00"),
        ("2025-03-31", "1800.00"),
    ]
    for snap_date, amount in amounts:
        db_session.add(
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date.fromisoformat(snap_date),
                amount=Decimal(amount),
            )
        )
    db_session.add(
        Transaction(
            user_id=test_user.id,
            type=TransactionType.income,
            date=date(2025, 2, 15),
            amount=Decimal("2000.00"),
            currency_id=ref_data["currency"].id,
            storage_account_id=account.id,
            income_source_id=ref_data["income_source"].id,
        )
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-03-31",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    stats = resp.json()["stats"]

    assert stats["accountable_period_count"] == 2
    assert float(stats["avg_income"]) == 1000.0
    assert float(stats["avg_profit"]) == 400.0
    assert float(stats["avg_expense"]) == 750.0


async def test_summary_income_window_covers_whole_first_period(
    auth_client, test_user, ref_data, db_session
):
    db_session.add(
        Transaction(
            user_id=test_user.id,
            type=TransactionType.income,
            date=date(2025, 3, 5),
            amount=Decimal("700.00"),
            currency_id=ref_data["currency"].id,
            storage_account_id=ref_data["account"].id,
            income_source_id=ref_data["income_source"].id,
        )
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-03-20",
            "date_to": "2025-03-31",
            "group_by": "month",
        },
    )
    assert resp.status_code == 200
    periods = resp.json()["periods"]
    assert len(periods) == 1
    assert periods[0]["period"] == "2025-03-01"
    assert float(periods[0]["income"]) == 700.0


async def test_summary_requires_target_currency_when_multi_currency(
    auth_client, test_user, ref_data, db_session
):
    await _new_currency_account(db_session, test_user, "EUR", "Broker")

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={"date_from": "2025-01-01", "date_to": "2025-01-31"},
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "analytics/currency_required"


async def test_summary_falls_back_to_base_currency(
    auth_client, test_user, ref_data, db_session
):
    await _new_currency_account(db_session, test_user, "EUR", "Broker")
    test_user.base_currency_code = "USD"
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary",
        params={"date_from": "2025-01-01", "date_to": "2025-01-31"},
    )
    assert resp.status_code == 200
    assert resp.json()["rate_coverage"]["base_currency"] == "USD"


async def test_explain_matches_the_summary_row_it_describes(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 31),
                amount=Decimal("1000.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 28),
                amount=Decimal("1500.00"),
            ),
            Transaction(
                user_id=test_user.id,
                type=TransactionType.income,
                date=date(2025, 2, 10),
                amount=Decimal("2000.00"),
                currency_id=ref_data["currency"].id,
                storage_account_id=account.id,
                income_source_id=ref_data["income_source"].id,
            ),
        ]
    )
    await db_session.flush()

    params = {"date_from": "2025-01-01", "date_to": "2025-02-28", "group_by": "month"}
    summary = await auth_client.get("/api/analytics/summary", params=params)
    feb_row = summary.json()["periods"][1]

    detail = await auth_client.get(
        "/api/analytics/summary/explain",
        params={"period": "2025-02-01", "group_by": "month"},
    )
    assert detail.status_code == 200
    data = detail.json()

    for field in ("income", "profit", "derived_expense"):
        assert float(data[field]) == float(feb_row[field]), field
    assert data["is_measured"] == feb_row["is_measured"]
    assert data["period_end"] == "2025-02-28"


async def test_explain_dates_a_delta_by_period_boundaries_not_snapshot_dates(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 5),
                amount=Decimal("900.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 3),
                amount=Decimal("400.00"),
            ),
        ]
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary/explain",
        params={"period": "2025-02-01", "group_by": "month"},
    )
    assert resp.status_code == 200
    entry = resp.json()["accounts"][0]

    assert entry["opening"]["date"] == "2025-02-01"
    assert entry["closing"]["date"] == "2025-02-28"
    assert entry["opening"]["measured_on"] == "2025-01-05"
    assert entry["closing"]["measured_on"] == "2025-02-03"
    assert float(entry["delta"]) == -500.0
    assert entry["is_opening_capital"] is False
    assert entry["remeasured_in_period"] is True


async def test_explain_flags_an_account_opened_this_period(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add(
        BalanceSnapshot(
            user_id=test_user.id,
            storage_account_id=account.id,
            date=date(2025, 1, 31),
            amount=Decimal("700.00"),
        )
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/summary/explain",
        params={"period": "2025-01-01", "group_by": "month"},
    )
    assert resp.status_code == 200
    data = resp.json()
    entry = data["accounts"][0]

    assert entry["opening"] is None
    assert entry["is_opening_capital"] is True
    assert float(data["opening_capital"]["USD"]) == 700.0
    assert float(data["profit"]) == 0.0


async def test_snapshot_timeline_movement_matches_the_summary(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 31),
                amount=Decimal("1000.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 28),
                amount=Decimal("1750.00"),
            ),
        ]
    )
    await db_session.flush()

    params = {"date_from": "2025-01-01", "date_to": "2025-02-28"}
    summary = await auth_client.get(
        "/api/analytics/summary", params={**params, "group_by": "month"}
    )
    feb_row = summary.json()["periods"][1]

    resp = await auth_client.get("/api/analytics/snapshot-timeline", params=params)
    assert resp.status_code == 200
    entries = resp.json()

    assert [e["date"] for e in entries] == ["2025-02-28", "2025-01-31"]
    feb_usd = next(c for c in entries[0]["currencies"] if c["code"] == "USD")

    assert float(feb_usd["delta"]) == float(feb_row["balance_change"]["USD"]) == 750.0
    assert float(feb_usd["total"]) == float(feb_row["balances"]["USD"]) == 1750.0


async def test_snapshot_timeline_reports_opening_capital_separately(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 31),
                amount=Decimal("1000.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 28),
                amount=Decimal("1200.00"),
            ),
        ]
    )
    second = await _account_at_new_location(
        db_session, test_user, ref_data["currency"].id, "Broker"
    )
    db_session.add(
        BalanceSnapshot(
            user_id=test_user.id,
            storage_account_id=second.id,
            date=date(2025, 2, 28),
            amount=Decimal("500000.00"),
        )
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/snapshot-timeline",
        params={"date_from": "2025-01-01", "date_to": "2025-02-28"},
    )
    assert resp.status_code == 200
    feb = resp.json()[0]
    usd = next(c for c in feb["currencies"] if c["code"] == "USD")

    assert float(usd["delta"]) == 200.0
    assert float(usd["opening_capital"]) == 500000.0
    assert float(usd["total"]) == 501200.0

    broker = next(r for r in feb["rows"] if r["label"] == "Broker USD")
    assert broker["is_opening_capital"] is True
    assert float(broker["delta"]) == 0.0


async def test_snapshot_timeline_compares_against_the_entry_before_the_window(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 31),
                amount=Decimal("1000.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 28),
                amount=Decimal("1200.00"),
            ),
        ]
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/snapshot-timeline",
        params={"date_from": "2025-02-01", "date_to": "2025-02-28"},
    )
    assert resp.status_code == 200
    entries = resp.json()

    assert [e["date"] for e in entries] == ["2025-02-28"]
    usd = next(c for c in entries[0]["currencies"] if c["code"] == "USD")
    assert float(usd["delta"]) == 200.0
    assert usd["opening_capital"] is None


async def test_snapshot_timeline_marks_carried_forward_rows_uneditable(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    second = await _account_at_new_location(
        db_session, test_user, ref_data["currency"].id, "Broker"
    )
    db_session.add_all(
        [
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 1, 31),
                amount=Decimal("1000.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=second.id,
                date=date(2025, 1, 31),
                amount=Decimal("50.00"),
            ),
            BalanceSnapshot(
                user_id=test_user.id,
                storage_account_id=account.id,
                date=date(2025, 2, 28),
                amount=Decimal("1200.00"),
            ),
        ]
    )
    await db_session.flush()

    resp = await auth_client.get(
        "/api/analytics/snapshot-timeline",
        params={"date_from": "2025-01-01", "date_to": "2025-02-28"},
    )
    feb = resp.json()[0]

    assert feb["captured_count"] == 1
    assert len(feb["rows"]) == 2

    carried = next(r for r in feb["rows"] if r["label"] == "Broker USD")
    assert carried["snapshot_id"] is None
    assert carried["since"] == "2025-01-31"

    fresh = next(r for r in feb["rows"] if r["label"] != "Broker USD")
    assert fresh["snapshot_id"] is not None
    assert fresh["since"] == "2025-02-28"


async def test_income_by_source_total_matches_the_summary_income(
    auth_client, test_user, ref_data, db_session
):
    account = ref_data["account"]
    db_session.add_all(
        [
            Transaction(
                user_id=test_user.id,
                type=TransactionType.income,
                date=date(2025, 3, 4),
                amount=Decimal("1200.00"),
                currency_id=ref_data["currency"].id,
                storage_account_id=account.id,
                income_source_id=ref_data["income_source"].id,
            ),
            Transaction(
                user_id=test_user.id,
                type=TransactionType.income,
                date=date(2025, 3, 20),
                amount=Decimal("300.00"),
                currency_id=ref_data["currency"].id,
                storage_account_id=account.id,
            ),
        ]
    )
    await db_session.flush()

    params = {"date_from": "2025-03-01", "date_to": "2025-03-31", "group_by": "month"}
    summary = await auth_client.get("/api/analytics/summary", params=params)
    by_source = await auth_client.get("/api/analytics/income-by-source", params=params)

    march_row = summary.json()["periods"][0]
    by_source_body = by_source.json()
    march_sources = by_source_body["periods"][0]

    assert float(march_sources["total"]) == float(march_row["income"]) == 1500.0
    assert float(march_sources["sources"]["Other"]) == 300.0
    assert (
        float(by_source_body["total"])
        == float(summary.json()["stats"]["total_income"])
        == 1500.0
    )


async def _seed_history(db_session, user, ref_data, months: int):
    for index in range(months):
        month = index + 1
        db_session.add(
            Transaction(
                user_id=user.id,
                type=TransactionType.income,
                date=date(2025, month, 15),
                amount=Decimal("1000.00") + index * Decimal("100.00"),
                currency_id=ref_data["currency"].id,
                storage_account_id=ref_data["account"].id,
                income_source_id=ref_data["income_source"].id,
            )
        )
        db_session.add(
            BalanceSnapshot(
                user_id=user.id,
                storage_account_id=ref_data["account"].id,
                date=date(2025, month, monthrange(2025, month)[1]),
                amount=Decimal("10000.00") + index * Decimal("500.00"),
            )
        )
    await db_session.flush()


async def _summary(auth_client, **overrides):
    params = {
        "date_from": "2025-01-01",
        "date_to": "2025-06-30",
        "group_by": "month",
    }
    params.update(overrides)
    resp = await auth_client.get("/api/analytics/summary", params=params)
    assert resp.status_code == 200
    return resp.json()


async def test_summary_omits_the_forecast_unless_it_is_asked_for(
    auth_client, test_user, ref_data, db_session
):
    await _seed_history(db_session, test_user, ref_data, months=6)

    assert (await _summary(auth_client))["forecast"] is None


async def test_the_forecast_continues_the_calendar_after_the_last_period(
    auth_client, test_user, ref_data, db_session
):
    await _seed_history(db_session, test_user, ref_data, months=6)

    forecast = (await _summary(auth_client, forecast=3))["forecast"]

    assert [row["period"] for row in forecast["periods"]] == [
        "2025-07-01",
        "2025-08-01",
        "2025-09-01",
    ]


async def test_the_forecast_reports_the_history_it_learned_from(
    auth_client, test_user, ref_data, db_session
):
    await _seed_history(db_session, test_user, ref_data, months=6)

    forecast = (await _summary(auth_client, forecast=3))["forecast"]

    assert forecast["history_points"]["profit"] == 5
    assert forecast["currency"] == "USD"


async def test_the_forecast_keeps_expense_as_income_minus_profit(
    auth_client, test_user, ref_data, db_session
):
    await _seed_history(db_session, test_user, ref_data, months=6)

    forecast = (await _summary(auth_client, forecast=6))["forecast"]

    for row in forecast["periods"]:
        expected = max(0.0, row["income"]["value"] - row["profit"]["value"])
        assert abs(row["derived_expense"]["value"] - expected) < 0.02


async def test_the_forecast_carries_the_balance_forward_by_the_projected_profit(
    auth_client, test_user, ref_data, db_session
):
    await _seed_history(db_session, test_user, ref_data, months=6)

    data = await _summary(auth_client, forecast=6)
    rows = data["forecast"]["periods"]
    anchor = data["periods"][-1]["balances"]["USD"]

    running = anchor
    for row in rows:
        running += row["profit"]["value"]
        assert abs(row["balance"]["value"] - running) < 0.02


async def test_the_forecast_band_widens_with_the_horizon(
    auth_client, test_user, ref_data, db_session
):
    await _seed_history(db_session, test_user, ref_data, months=6)

    rows = (await _summary(auth_client, forecast=6))["forecast"]["periods"]
    widths = [row["balance"]["high"] - row["balance"]["low"] for row in rows]

    assert widths == sorted(widths)


async def test_the_forecast_brackets_its_own_projection(
    auth_client, test_user, ref_data, db_session
):
    await _seed_history(db_session, test_user, ref_data, months=6)

    rows = (await _summary(auth_client, forecast=6))["forecast"]["periods"]

    for row in rows:
        for metric in ("income", "profit", "derived_expense", "balance"):
            point = row[metric]
            assert point["low"] <= point["value"] <= point["high"]


async def test_too_little_history_yields_no_forecast(
    auth_client, test_user, ref_data, db_session
):
    await _seed_history(db_session, test_user, ref_data, months=2)

    data = await _summary(auth_client, date_to="2025-02-28", forecast=6)

    assert data["forecast"] is None


async def test_an_out_of_range_horizon_is_rejected(auth_client, test_user, ref_data):
    resp = await auth_client.get(
        "/api/analytics/summary",
        params={
            "date_from": "2025-01-01",
            "date_to": "2025-06-30",
            "group_by": "month",
            "forecast": 99,
        },
    )

    assert resp.status_code == 422
