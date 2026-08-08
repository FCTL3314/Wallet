from datetime import date
from decimal import Decimal

from app.domain.balances import (
    AccountBalance,
    AccountInfo,
    BalanceTimeline,
    account_label,
    account_movements,
    split_balance_movement,
    totals_by_currency,
)


def balance(
    amount: str, currency: str = "USD", as_of: date | None = None
) -> AccountBalance:
    return AccountBalance(
        currency=currency,
        amount=Decimal(amount),
        as_of=as_of or date(2026, 7, 11),
        snapshot_id=1,
    )


def test_a_newly_tracked_account_is_capital_not_profit() -> None:
    movements = account_movements({}, {1: balance("8119.00")})

    assert movements[0].is_opening_capital is True
    assert movements[0].delta == Decimal("0")


def test_a_tracked_account_reports_its_change() -> None:
    movements = account_movements({1: balance("8119.00")}, {1: balance("8019.17")})

    assert movements[0].is_opening_capital is False
    assert movements[0].delta == Decimal("-99.83")


def test_an_account_that_disappears_has_no_measurable_movement() -> None:
    movements = account_movements({1: balance("500.00")}, {})

    assert movements[0].closing is None
    assert movements[0].delta == Decimal("0")


def test_opening_capital_never_lands_in_the_profit_bucket() -> None:
    balance_change, opening_capital = split_balance_movement(
        {1: balance("100.00")},
        {1: balance("150.00"), 2: balance("900.00")},
    )

    assert balance_change == {"USD": Decimal("50.00")}
    assert opening_capital == {"USD": Decimal("900.00")}


def test_an_account_without_a_closing_balance_feeds_neither_bucket() -> None:
    balance_change, opening_capital = split_balance_movement({1: balance("100.00")}, {})

    assert balance_change == {}
    assert opening_capital == {}


def test_movement_is_split_per_currency() -> None:
    balance_change, _ = split_balance_movement(
        {1: balance("100.00", "USD"), 2: balance("50.00", "EUR")},
        {1: balance("120.00", "USD"), 2: balance("45.00", "EUR")},
    )

    assert balance_change == {"USD": Decimal("20.00"), "EUR": Decimal("-5.00")}


def test_totals_add_up_accounts_sharing_a_currency() -> None:
    totals = totals_by_currency(
        {
            1: balance("100.00", "USD"),
            2: balance("250.00", "USD"),
            3: balance("70.00", "EUR"),
        }
    )

    assert totals == {"USD": Decimal("350.00"), "EUR": Decimal("70.00")}


def test_remeasured_accounts_only_counts_snapshots_inside_the_window() -> None:
    timeline = BalanceTimeline(
        dates_by_account={
            1: [date(2026, 6, 10)],
            2: [date(2026, 7, 11)],
        }
    )

    assert timeline.remeasured_accounts(date(2026, 7, 1), date(2026, 7, 31)) == {2}


def test_a_snapshot_on_the_boundary_counts_as_inside() -> None:
    timeline = BalanceTimeline(dates_by_account={1: [date(2026, 7, 31)]})

    assert timeline.remeasured_accounts(date(2026, 7, 1), date(2026, 7, 31)) == {1}


def test_balances_at_an_untracked_date_is_empty_rather_than_an_error() -> None:
    assert BalanceTimeline().balances_at(date(2026, 7, 31)) == {}


def test_account_label_falls_back_to_the_id_when_the_account_is_unknown() -> None:
    directory = {1: AccountInfo(account_id=1, location="Alfa Bank", currency="USD")}

    assert account_label(directory, 1) == "Alfa Bank USD"
    assert account_label(directory, 99) == "Account #99"
