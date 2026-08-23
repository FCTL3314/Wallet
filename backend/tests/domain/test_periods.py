from datetime import date

from app.domain.periods import GroupBy, Period, extend_periods, generate_periods


def test_month_periods_cover_whole_calendar_months() -> None:
    periods = generate_periods(date(2026, 1, 15), date(2026, 3, 2), GroupBy.month)

    assert [(p.start, p.end) for p in periods] == [
        (date(2026, 1, 1), date(2026, 1, 31)),
        (date(2026, 2, 1), date(2026, 2, 28)),
        (date(2026, 3, 1), date(2026, 3, 31)),
    ]


def test_a_partial_request_still_yields_whole_periods() -> None:
    periods = generate_periods(date(2026, 3, 15), date(2026, 8, 2), GroupBy.month)

    assert periods[0].start == date(2026, 3, 1)
    assert periods[-1].end == date(2026, 8, 31)


def test_february_length_follows_the_leap_year() -> None:
    assert generate_periods(date(2024, 2, 5), date(2024, 2, 5), GroupBy.month)[
        0
    ].end == date(2024, 2, 29)
    assert generate_periods(date(2026, 2, 5), date(2026, 2, 5), GroupBy.month)[
        0
    ].end == date(2026, 2, 28)


def test_quarters_snap_back_to_the_quarter_that_contains_the_start() -> None:
    periods = generate_periods(date(2026, 5, 20), date(2026, 8, 1), GroupBy.quarter)

    assert [(p.start, p.end) for p in periods] == [
        (date(2026, 4, 1), date(2026, 6, 30)),
        (date(2026, 7, 1), date(2026, 9, 30)),
    ]


def test_quarters_roll_into_the_next_year() -> None:
    periods = generate_periods(date(2026, 11, 1), date(2027, 2, 1), GroupBy.quarter)

    assert [(p.start, p.end) for p in periods] == [
        (date(2026, 10, 1), date(2026, 12, 31)),
        (date(2027, 1, 1), date(2027, 3, 31)),
    ]


def test_years_span_january_to_december() -> None:
    periods = generate_periods(date(2025, 6, 1), date(2026, 2, 1), GroupBy.year)

    assert [(p.start, p.end) for p in periods] == [
        (date(2025, 1, 1), date(2025, 12, 31)),
        (date(2026, 1, 1), date(2026, 12, 31)),
    ]


def test_a_reversed_range_produces_nothing() -> None:
    assert generate_periods(date(2026, 5, 1), date(2026, 1, 1), GroupBy.month) == []


def test_previous_end_is_the_day_before_the_period_opens() -> None:
    period = Period(date(2026, 7, 1), date(2026, 7, 31))

    assert period.previous_end == date(2026, 6, 30)


def test_previous_end_crosses_the_year_boundary() -> None:
    assert Period(date(2026, 1, 1), date(2026, 1, 31)).previous_end == date(
        2025, 12, 31
    )


def test_label_is_the_iso_start_date() -> None:
    assert Period(date(2026, 7, 1), date(2026, 7, 31)).label == "2026-07-01"


def test_contains_is_inclusive_of_both_ends() -> None:
    period = Period(date(2026, 7, 1), date(2026, 7, 31))

    assert period.contains(date(2026, 7, 1))
    assert period.contains(date(2026, 7, 31))
    assert not period.contains(date(2026, 6, 30))
    assert not period.contains(date(2026, 8, 1))


def test_extending_moves_past_the_anchor_period() -> None:
    august = Period(date(2026, 8, 1), date(2026, 8, 31))

    ahead = extend_periods(august, 3, GroupBy.month)

    assert [p.label for p in ahead] == ["2026-09-01", "2026-10-01", "2026-11-01"]


def test_extending_crosses_the_year_boundary() -> None:
    december = Period(date(2026, 12, 1), date(2026, 12, 31))

    ahead = extend_periods(december, 2, GroupBy.month)

    assert [p.label for p in ahead] == ["2027-01-01", "2027-02-01"]


def test_extending_follows_the_grouping_calendar() -> None:
    q4 = Period(date(2026, 10, 1), date(2026, 12, 31))

    ahead = extend_periods(q4, 2, GroupBy.quarter)

    assert [p.label for p in ahead] == ["2027-01-01", "2027-04-01"]


def test_extending_normalises_an_anchor_that_is_not_a_whole_period() -> None:
    partial = Period(date(2026, 8, 1), date(2026, 8, 12))

    ahead = extend_periods(partial, 1, GroupBy.month)

    assert [p.label for p in ahead] == ["2026-09-01"]


def test_extending_by_nothing_yields_nothing() -> None:
    august = Period(date(2026, 8, 1), date(2026, 8, 31))

    assert extend_periods(august, 0, GroupBy.month) == []
