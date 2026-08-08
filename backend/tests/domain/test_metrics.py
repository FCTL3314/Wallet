from datetime import date
from decimal import Decimal

from app.domain.balances import AccountBalance
from app.domain.metrics import (
    ActivePeriod,
    MetricAccumulator,
    compute_period_metrics,
    growth_stat,
    pct_change,
)
from app.domain.money import MoneyConverter
from app.domain.periods import Period

JULY = Period(date(2026, 7, 1), date(2026, 7, 31))
PLAIN = MoneyConverter(None)


def balance(amount: str, currency: str = "USD") -> AccountBalance:
    return AccountBalance(
        currency=currency,
        amount=Decimal(amount),
        as_of=date(2026, 7, 11),
        snapshot_id=1,
    )


def measure(
    prev: dict[int, AccountBalance],
    cur: dict[int, AccountBalance],
    income: dict[str, Decimal] | None = None,
    remeasured: set[int] | None = None,
    converter: MoneyConverter = PLAIN,
):
    return compute_period_metrics(
        period=JULY,
        prev_accounts=prev,
        cur_accounts=cur,
        income_by_currency=income or {},
        remeasured_accounts=remeasured if remeasured is not None else {1},
        converter=converter,
    )


def test_profit_is_the_change_in_what_is_held() -> None:
    metrics = measure({1: balance("8119.00")}, {1: balance("8019.17")})

    assert metrics.profit == Decimal("-99.83")


def test_expense_is_income_minus_profit() -> None:
    metrics = measure(
        {1: balance("1000.00")},
        {1: balance("1200.00")},
        income={"USD": Decimal("500.00")},
    )

    assert metrics.profit == Decimal("200.00")
    assert metrics.derived_expense == Decimal("300.00")


def test_expense_never_goes_negative() -> None:
    metrics = measure(
        {1: balance("1000.00")},
        {1: balance("2000.00")},
        income={"USD": Decimal("100.00")},
    )

    assert metrics.derived_expense == Decimal("0")


def test_an_unmeasured_period_derives_no_expense() -> None:
    metrics = measure(
        {1: balance("1000.00")},
        {1: balance("1000.00")},
        income={"USD": Decimal("500.00")},
        remeasured=set(),
    )

    assert metrics.is_measured is False
    assert metrics.derived_expense == Decimal("0")


def test_the_first_tracked_balance_is_a_bootstrap_period() -> None:
    metrics = measure({}, {1: balance("700.00")}, remeasured={1})

    assert metrics.is_bootstrap is True
    assert metrics.profit == Decimal("0")
    assert metrics.opening_capital == {"USD": Decimal("700.00")}


def test_a_debt_only_opening_still_counts_as_bootstrap() -> None:
    metrics = measure({}, {1: balance("-500.00")}, remeasured={1})

    assert metrics.is_bootstrap is True


def test_measurement_requires_re_counting_an_already_tracked_account() -> None:
    metrics = measure(
        {1: balance("100.00")},
        {1: balance("100.00"), 2: balance("900.00")},
        remeasured={2},
    )

    assert metrics.is_measured is False


class TestAverages:
    def test_averages_share_one_denominator(self) -> None:
        accumulator = MetricAccumulator()
        accumulator.add(
            measure(
                {1: balance("100.00")},
                {1: balance("200.00")},
                income={"USD": Decimal("150.00")},
            )
        )
        accumulator.add(
            measure(
                {1: balance("200.00")},
                {1: balance("500.00")},
                income={"USD": Decimal("450.00")},
            )
        )

        assert accumulator.accountable_count == 2
        assert accumulator.avg_income == Decimal("300.00")
        assert accumulator.avg_profit == Decimal("200.00")

    def test_unmeasured_periods_stay_out_of_the_averages(self) -> None:
        accumulator = MetricAccumulator()
        accumulator.add(
            measure(
                {1: balance("100.00")},
                {1: balance("200.00")},
                income={"USD": Decimal("100.00")},
            )
        )
        accumulator.add(
            measure(
                {1: balance("200.00")},
                {1: balance("200.00")},
                income={"USD": Decimal("999.00")},
                remeasured=set(),
            )
        )

        assert accumulator.accountable_count == 1
        assert accumulator.avg_income == Decimal("100.00")

    def test_total_income_still_counts_every_period(self) -> None:
        accumulator = MetricAccumulator()
        accumulator.add(
            measure(
                {1: balance("200.00")},
                {1: balance("200.00")},
                income={"USD": Decimal("999.00")},
                remeasured=set(),
            )
        )

        assert accumulator.total_income == Decimal("999.00")
        assert accumulator.accountable_count == 0

    def test_an_empty_accumulator_averages_to_zero_rather_than_dividing_by_zero(
        self,
    ) -> None:
        assert MetricAccumulator().avg_income == Decimal("0")


class TestGrowth:
    def test_growth_spans_first_to_last(self) -> None:
        stat = growth_stat(
            [
                ActivePeriod("2026-01-01", Decimal("100"), Decimal("10")),
                ActivePeriod("2026-02-01", Decimal("150"), Decimal("20")),
                ActivePeriod("2026-03-01", Decimal("200"), Decimal("30")),
            ],
            "income",
        )

        assert stat is not None
        assert stat.delta == Decimal("100")
        assert stat.pct == Decimal("100.00")
        assert stat.from_period == "2026-01-01"
        assert stat.to_period == "2026-03-01"

    def test_a_single_period_has_nothing_to_grow_from(self) -> None:
        assert (
            growth_stat(
                [ActivePeriod("2026-01-01", Decimal("100"), Decimal("10"))], "income"
            )
            is None
        )


def test_pct_change_declines_to_divide_by_zero() -> None:
    assert pct_change(Decimal("100"), Decimal("0")) is None
    assert pct_change(Decimal("150"), Decimal("100")) == Decimal("50.00")
