from datetime import date
from decimal import Decimal

from app.domain.forecast import (
    LEVEL,
    TREND,
    Observation,
    build_forecast,
    forecast_basis,
)
from app.domain.metrics import PeriodMetrics
from app.domain.periods import Period


def month(index: int) -> Period:
    return Period(date(2026, index, 1), date(2026, index, 28))


def entry(
    index: int,
    income: str = "100",
    profit: str = "50",
    is_bootstrap: bool = False,
    is_measured: bool = True,
) -> PeriodMetrics:
    return PeriodMetrics(
        period=month(index),
        income=Decimal(income),
        profit=Decimal(profit),
        derived_expense=Decimal("0"),
        balances={},
        balance_change={},
        opening_capital={},
        income_by_currency={},
        is_bootstrap=is_bootstrap,
        is_measured=is_measured,
        converted_balance=None,
        conversion_missing=[],
    )


def observations(values: list[str], start: int = 0) -> list[Observation]:
    return [(start + i, Decimal(v)) for i, v in enumerate(values)]


def test_a_flat_history_forecasts_the_same_flat_value() -> None:
    flat = observations(["100"] * 6)

    forecast = build_forecast(flat, flat, Decimal("1000"), origin=5, horizon=3)

    assert forecast is not None
    assert [m.income.value for m in forecast.metrics] == [Decimal("100.00")] * 3


def test_a_flat_history_leaves_no_uncertainty_band() -> None:
    flat = observations(["100"] * 6)

    forecast = build_forecast(flat, flat, Decimal("1000"), origin=5, horizon=3)

    assert forecast is not None
    first = forecast.metrics[0].income
    assert first.low == first.value == first.high


def test_a_rising_history_keeps_rising_but_damped() -> None:
    rising = observations(["100", "200", "300", "400", "500", "600"])

    forecast = build_forecast(rising, rising, Decimal("0"), origin=5, horizon=3)

    assert forecast is not None
    values = [m.income.value for m in forecast.metrics]
    assert values[0] > Decimal("600")
    assert values[0] < Decimal("700")
    assert values[0] < values[1] < values[2]


def test_damping_keeps_a_long_horizon_from_running_away() -> None:
    rising = observations(["100", "200", "300", "400", "500", "600"])

    forecast = build_forecast(rising, rising, Decimal("0"), origin=5, horizon=12)

    assert forecast is not None
    undamped = Decimal("600") + Decimal("100") * 12
    assert forecast.metrics[-1].income.value < undamped


def test_balance_accumulates_the_forecast_profit() -> None:
    flat = observations(["100"] * 6)

    forecast = build_forecast(flat, flat, Decimal("1000"), origin=5, horizon=3)

    assert forecast is not None
    assert [m.balance.value for m in forecast.metrics] == [
        Decimal("1100.00"),
        Decimal("1200.00"),
        Decimal("1300.00"),
    ]


def test_expense_stays_the_difference_between_income_and_profit() -> None:
    income = observations(["500"] * 6)
    profit = observations(["200"] * 6)

    forecast = build_forecast(income, profit, Decimal("0"), origin=5, horizon=2)

    assert forecast is not None
    for entry in forecast.metrics:
        assert entry.derived_expense.value == entry.income.value - entry.profit.value


def test_expense_never_goes_negative() -> None:
    income = observations(["100"] * 6)
    profit = observations(["400"] * 6)

    forecast = build_forecast(income, profit, Decimal("0"), origin=5, horizon=2)

    assert forecast is not None
    assert all(m.derived_expense.value == Decimal("0") for m in forecast.metrics)


def test_income_is_never_forecast_below_zero() -> None:
    falling = observations(["500", "400", "300", "200", "100", "0"])

    forecast = build_forecast(falling, falling, Decimal("0"), origin=5, horizon=12)

    assert forecast is not None
    assert all(m.income.value >= Decimal("0") for m in forecast.metrics)
    assert all(m.income.low >= Decimal("0") for m in forecast.metrics)


def test_profit_may_be_forecast_negative() -> None:
    falling = observations(["300", "200", "100", "0", "-100", "-200"])

    forecast = build_forecast(falling, falling, Decimal("0"), origin=5, horizon=2)

    assert forecast is not None
    assert forecast.metrics[0].profit.value < Decimal("0")


def test_the_band_widens_with_the_horizon() -> None:
    noisy = observations(["100", "180", "90", "210", "120", "190"])

    forecast = build_forecast(noisy, noisy, Decimal("0"), origin=5, horizon=6)

    assert forecast is not None
    widths = [m.income.high - m.income.low for m in forecast.metrics]
    assert widths[0] < widths[-1]


def test_a_short_history_falls_back_to_a_level_forecast() -> None:
    short = observations(["100", "200", "300", "400"])

    forecast = build_forecast(short, short, Decimal("0"), origin=3, horizon=3)

    assert forecast is not None
    assert forecast.method == LEVEL
    values = [m.income.value for m in forecast.metrics]
    assert values[0] == values[1] == values[2]


def test_a_long_history_uses_the_trend_method() -> None:
    long = observations(["100", "200", "300", "400", "500"])

    forecast = build_forecast(long, long, Decimal("0"), origin=4, horizon=1)

    assert forecast is not None
    assert forecast.method == TREND


def test_the_weakest_series_decides_the_method() -> None:
    income = observations(["100", "200", "300", "400", "500", "600"])
    profit = [income[0], income[2], income[4]]

    forecast = build_forecast(income, profit, Decimal("0"), origin=5, horizon=1)

    assert forecast is not None
    assert forecast.method == LEVEL


def test_too_little_history_yields_no_forecast() -> None:
    two_points = observations(["100", "200"])

    assert build_forecast(two_points, two_points, Decimal("0"), 1, 3) is None


def test_a_gap_between_measured_periods_is_not_compressed_into_a_steeper_trend() -> (
    None
):
    rise = ["100", "200", "300", "400", "500"]
    every_other = [(x, Decimal(v)) for x, v in zip(range(0, 9, 2), rise)]
    consecutive = observations(rise)

    spread_out = build_forecast(
        observations(["100"] * 9), every_other, Decimal("0"), origin=8, horizon=1
    )
    packed = build_forecast(
        observations(["100"] * 5), consecutive, Decimal("0"), origin=4, horizon=1
    )

    assert spread_out is not None and packed is not None
    assert spread_out.metrics[0].profit.value < packed.metrics[0].profit.value


def test_a_zero_horizon_yields_no_forecast() -> None:
    flat = observations(["100"] * 6)

    assert build_forecast(flat, flat, Decimal("0"), origin=5, horizon=0) is None


def test_history_point_counts_are_reported_per_series() -> None:
    income = observations(["100"] * 6)
    profit = observations(["50"] * 4)

    forecast = build_forecast(income, profit, Decimal("0"), origin=5, horizon=1)

    assert forecast is not None
    assert forecast.income_points == 6
    assert forecast.profit_points == 4


def test_an_unmeasured_period_is_kept_for_income_but_not_for_profit() -> None:
    history = [entry(1), entry(2, is_measured=False), entry(3)]

    basis = forecast_basis(history, date(2026, 12, 31))

    assert basis is not None
    assert [index for index, _ in basis.income] == [0, 1, 2]
    assert [index for index, _ in basis.profit] == [0, 2]


def test_the_bootstrap_period_is_never_learned_from() -> None:
    history = [entry(1, is_bootstrap=True), entry(2), entry(3)]

    basis = forecast_basis(history, date(2026, 12, 31))

    assert basis is not None
    assert [index for index, _ in basis.income] == [1, 2]
    assert [index for index, _ in basis.profit] == [1, 2]


def test_a_period_that_has_not_finished_yet_is_not_learned_from() -> None:
    history = [entry(1), entry(2), entry(3)]

    basis = forecast_basis(history, date(2026, 3, 10))

    assert basis is not None
    assert [index for index, _ in basis.income] == [0, 1]
    assert [index for index, _ in basis.profit] == [0, 1]


def test_the_projection_starts_at_the_period_still_in_progress() -> None:
    history = [entry(1), entry(2), entry(3)]

    basis = forecast_basis(history, date(2026, 3, 10))

    assert basis is not None
    assert basis.origin == 1


def test_the_projection_starts_after_the_last_period_once_it_has_ended() -> None:
    history = [entry(1), entry(2), entry(3)]

    basis = forecast_basis(history, date(2026, 12, 31))

    assert basis is not None
    assert basis.origin == 2


def test_an_unrecorded_tail_still_moves_the_projection_start_forward() -> None:
    history = [entry(1), entry(2), entry(3, income="0", is_measured=False)]

    basis = forecast_basis(history, date(2026, 12, 31))

    assert basis is not None
    assert [index for index, _ in basis.income] == [0, 1]
    assert basis.origin == 2


def test_a_history_where_nothing_has_finished_yields_no_basis() -> None:
    history = [entry(1), entry(2)]

    assert forecast_basis(history, date(2025, 12, 31)) is None


def test_skipped_periods_keep_their_calendar_position() -> None:
    history = [entry(1), entry(2, is_measured=False), entry(3), entry(4)]

    basis = forecast_basis(history, date(2026, 12, 31))

    assert basis is not None
    assert [index for index, _ in basis.profit] == [0, 2, 3]


def test_periods_after_the_last_record_are_not_read_as_zero_income() -> None:
    history = [entry(1), entry(2), entry(3)] + [
        entry(m, income="0", profit="0", is_measured=False) for m in (4, 5, 6)
    ]

    basis = forecast_basis(history, date(2026, 12, 31))

    assert basis is not None
    assert [index for index, _ in basis.income] == [0, 1, 2]
    assert [index for index, _ in basis.profit] == [0, 1, 2]


def test_a_quiet_month_between_records_still_counts_as_zero_income() -> None:
    history = [entry(1), entry(2, income="0"), entry(3)]

    basis = forecast_basis(history, date(2026, 12, 31))

    assert basis is not None
    assert [index for index, _ in basis.income] == [0, 1, 2]


def test_a_range_with_nothing_recorded_yields_no_observations() -> None:
    history = [entry(m, income="0", is_measured=False) for m in (1, 2, 3)]

    basis = forecast_basis(history, date(2026, 12, 31))

    assert basis is not None
    assert basis.income == []
    assert basis.profit == []


def test_a_gap_since_the_last_record_is_damped_like_any_other_distance() -> None:
    rising = observations(["100", "200", "300", "400", "500", "600"])

    adjacent = build_forecast(rising, rising, Decimal("0"), origin=5, horizon=1)
    after_gap = build_forecast(rising, rising, Decimal("0"), origin=11, horizon=1)

    assert adjacent is not None and after_gap is not None
    undamped_gap = Decimal("600") + Decimal("100") * 7
    assert after_gap.metrics[0].income.value > adjacent.metrics[0].income.value
    assert after_gap.metrics[0].income.value < undamped_gap


def test_a_gap_since_the_last_record_widens_the_band() -> None:
    noisy = observations(["100", "180", "90", "210", "120", "190"])

    adjacent = build_forecast(noisy, noisy, Decimal("0"), origin=5, horizon=1)
    after_gap = build_forecast(noisy, noisy, Decimal("0"), origin=11, horizon=1)

    assert adjacent is not None and after_gap is not None
    near = adjacent.metrics[0].income
    far = after_gap.metrics[0].income
    assert (far.high - far.low) > (near.high - near.low)


def test_a_series_that_levels_off_is_not_projected_off_its_recent_level() -> None:
    climb_then_plateau = observations(
        ["1200", "1800", "2400", "2900", "3395", "3834", "3894"]
    )
    latest = Decimal("3894")

    forecast = build_forecast(
        climb_then_plateau, climb_then_plateau, Decimal("0"), origin=7, horizon=2
    )

    assert forecast is not None
    next_period = forecast.metrics[-1].income.value
    assert latest < next_period < latest * Decimal("1.15")


def test_a_decelerating_series_does_not_accelerate_in_the_forecast() -> None:
    decelerating = observations(
        ["1000", "2000", "2800", "3300", "3600", "3750", "3800"]
    )

    forecast = build_forecast(
        decelerating, decelerating, Decimal("0"), origin=6, horizon=3
    )

    assert forecast is not None
    steps = [m.income.value for m in forecast.metrics]
    increments = [steps[0] - Decimal("3800")] + [
        steps[i] - steps[i - 1] for i in range(1, len(steps))
    ]
    average_step = (Decimal("3800") - Decimal("1000")) / 6
    assert increments == sorted(increments, reverse=True)
    assert increments[0] < average_step
