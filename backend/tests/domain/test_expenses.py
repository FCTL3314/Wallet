from datetime import date
from decimal import Decimal

from app.domain.expenses import (
    BudgetedCategory,
    budget_currency,
    plan_by_tag,
    plan_totals,
)
from app.domain.money import RateResult


def test_overlapping_tags_share_items_but_total_counts_each_once():
    categories = [
        BudgetedCategory(1, "Phone", Decimal("12"), ["Home", "Work", "home"], "EUR"),
        BudgetedCategory(2, "Internet", Decimal("20"), ["WORK"], "USD"),
        BudgetedCategory(3, "Food", Decimal("5"), [], "USD"),
    ]
    rates = {"EUR": RateResult(Decimal("1.5"), "manual", date(2026, 1, 1), "ok")}

    result = plan_totals(categories, rates, "USD")
    assert result["total"] == 43
    assert result["totals"] == {"EUR": 12, "USD": 25}
    groups = {
        group["tag"] and group["tag"].casefold(): group
        for group in plan_by_tag(categories, rates, "USD")
    }
    assert groups["home"]["total"] == 18
    assert groups["home"]["count"] == 1
    assert groups["home"]["category_ids"] == [1]
    assert groups["work"]["category_ids"] == [1, 2]
    assert groups[None]["category_ids"] == [3]
    assert groups["work"]["total"] == 38
    assert groups[None]["total"] == 5


def test_missing_rates_only_affect_groups_that_need_them():
    categories = [
        BudgetedCategory(1, "Phone", Decimal("12"), ["home"], "EUR"),
        BudgetedCategory(2, "Internet", Decimal("20"), ["work"], "USD"),
        BudgetedCategory(3, "Legacy", Decimal("5"), [], None),
    ]

    result = plan_totals(categories, {}, "USD")
    assert result["total"] is None
    assert result["missing_rates"] == ["EUR"]
    assert result["unassigned_amount"] == 5
    groups = {group["tag"]: group for group in plan_by_tag(categories, {}, "USD")}
    assert groups["home"]["total"] is None
    assert groups["work"]["total"] == 20
    assert groups[None]["total"] is None


def test_default_currency_matches_original_budget_display():
    assert budget_currency(["BYN", "USD", "EUR"], "EUR") == "EUR"
    assert budget_currency(["BYN", "USD", "EUR"], None) == "USD"
    assert budget_currency(["BYN", "EUR"], None) == "BYN"
    assert budget_currency([], None) is None
