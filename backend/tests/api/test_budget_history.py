from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import delete, func, select, update

from app.models import BudgetRevision, Currency, ExpenseCategory, User

HISTORY = "/api/analytics/budget-history"
CATEGORIES = "/api/expense-categories/"


async def test_history_preserves_edits_and_totals_after_removal(
    auth_client, ref_data, other_auth_client
):
    category = ref_data["expense_category"]
    url = f"{CATEGORIES}{category.id}"
    created = await auth_client.post(
        CATEGORIES, json={"name": "Rent", "budgeted_amount": 1000}
    )
    assert created.status_code == 201
    change = await auth_client.put(url, json={"budgeted_amount": 600})
    assert change.status_code == 200
    await auth_client.put(url, json={"name": "Groceries", "budgeted_amount": "600.00"})
    await auth_client.post(
        f"{CATEGORIES}assign-tag", json={"category_ids": [category.id], "tag": "Home"}
    )
    await auth_client.put(url, json={"budgeted_amount": 450})
    assert (await auth_client.put(url, json={"budgeted_amount": -1})).status_code == 422
    assert (
        await other_auth_client.put(url, json={"budgeted_amount": 1})
    ).status_code == 404
    assert (
        await auth_client.delete(f"{CATEGORIES}{created.json()['id']}")
    ).status_code == 204

    history = (await auth_client.get(HISTORY)).json()
    assert history["before"]["total"] == 0
    assert history["after"]["total"] == 450
    assert history["delta"] == 450
    assert history["pct"] is None
    removal, decrease, increase, rent, food = history["changes"]
    assert increase["category_name"] == "Food"
    assert increase["before"] == {"amount": 500, "currency_code": "USD"}
    assert increase["after"] == {"amount": 600, "currency_code": "USD"}
    assert increase["delta"] == 100
    assert increase["pct"] == 20
    assert (increase["plan_before"], increase["plan_after"]) == (1500, 1600)
    assert decrease["category_name"] == "Groceries"
    assert (decrease["delta"], decrease["pct"]) == (-150, -25)
    assert removal["category_name"] == "Rent"
    assert removal["before"] == rent["after"]
    assert removal["after"] is None
    assert (removal["delta"], removal["pct"]) == (-1000, -100)
    assert food["before"] is None
    assert food["pct"] is None
    assert (await other_auth_client.get(HISTORY)).json()["changes"] == []

    period = (
        await auth_client.get(
            HISTORY,
            params={
                "since": increase["changed_at"],
                "until": removal["changed_at"],
            },
        )
    ).json()
    assert [row["id"] for row in period["changes"]] == [decrease["id"], increase["id"]]
    assert (period["before"]["total"], period["after"]["total"]) == (1500, 1450)
    assert period["delta"] == -50
    assert period["pct"] == pytest.approx(-100 / 30)
    (summary,) = period["by_category"]
    assert summary["before"] == increase["before"]
    assert summary["after"] == decrease["after"]
    assert (summary["delta"], summary["pct"]) == (-50, -10)
    idle = (
        await auth_client.get(
            HISTORY,
            params={
                "since": datetime.fromisoformat(removal["changed_at"])
                + timedelta(seconds=1),
            },
        )
    ).json()
    assert idle["before"]["total"] == idle["after"]["total"] == 450
    assert idle["changes"] == []


async def test_existing_plan_is_the_baseline_not_an_increase(
    auth_client, db_session, ref_data
):
    category = ref_data["expense_category"]
    await db_session.execute(
        update(BudgetRevision)
        .where(BudgetRevision.user_id == category.user_id)
        .values(is_baseline=True)
    )
    initial = (await auth_client.get(HISTORY)).json()
    assert initial["started_at"] is not None
    assert initial["changes"] == []
    assert initial["before"]["total"] == initial["after"]["total"] == 500
    await auth_client.put(
        f"{CATEGORIES}{category.id}", json={"budgeted_amount": "500.00000001"}
    )
    result = (await auth_client.get(HISTORY)).json()
    assert result["delta"] == 0.00000001
    assert result["changes"][0]["delta"] == 0.00000001


async def test_currency_changes_use_one_rate_for_both_sides(
    auth_client, db_session, ref_data, exchange_rates
):
    category = ref_data["expense_category"]
    db_session.add(Currency(code="EUR", symbol="€", user_id=category.user_id))
    await db_session.flush()
    await auth_client.put(f"{CATEGORIES}{category.id}", json={"currency_code": "EUR"})
    change = (await auth_client.get(HISTORY)).json()["changes"][0]
    assert change["before"]["currency_code"] == "USD"
    assert change["after"]["currency_code"] == "EUR"
    assert (change["currency"], change["delta"], change["pct"]) == ("USD", 42.5, 8.5)
    assert change["plan_after"] == 542.5


async def test_missing_rates_do_not_hide_original_values_or_invent_deltas(
    auth_client, db_session, ref_data
):
    category = ref_data["expense_category"]
    db_session.add(Currency(code="EUR", symbol="€", user_id=category.user_id))
    await db_session.flush()
    url = f"{CATEGORIES}{category.id}"
    await auth_client.put(url, json={"currency_code": "EUR"})
    await auth_client.put(url, json={"budgeted_amount": 750})
    result = (await auth_client.get(HISTORY)).json()
    increase, switch, _ = result["changes"]
    assert switch["delta"] is None and switch["pct"] is None
    assert switch["after"]["amount"] == 500
    assert (increase["delta"], increase["pct"], increase["currency"]) == (
        250,
        50,
        "EUR",
    )
    assert result["after"]["totals"] == {"EUR": 750}
    assert result["after"]["missing_rates"] == ["EUR"]
    assert result["delta"] is None and result["pct"] is None


async def test_budget_revisions_follow_rollback_and_user_deletion(db_session, ref_data):
    category = ref_data["expense_category"]
    user_id = category.user_id
    transaction = await db_session.begin_nested()
    await db_session.execute(
        update(ExpenseCategory)
        .where(ExpenseCategory.id == category.id)
        .values(budgeted_amount=Decimal("850"))
    )
    await transaction.rollback()
    count = (
        select(func.count())
        .select_from(BudgetRevision)
        .where(BudgetRevision.user_id == user_id)
    )
    assert await db_session.scalar(count) == 1
    await db_session.execute(delete(User).where(User.id == user_id))
    assert await db_session.scalar(count) == 0


async def test_invalid_budget_range_and_currency(auth_client):
    timestamp = "2026-03-01T00:00:00Z"
    for params in [
        {"since": timestamp, "until": timestamp},
        {"since": "2026-01-01"},
        {"convert_to": "ZZZ"},
    ]:
        assert (await auth_client.get(HISTORY, params=params)).status_code == 422
