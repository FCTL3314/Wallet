from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum


class GroupBy(str, Enum):
    month = "month"
    quarter = "quarter"
    year = "year"


@dataclass(frozen=True)
class Period:
    start: date
    end: date

    @property
    def label(self) -> str:
        return self.start.isoformat()

    @property
    def previous_end(self) -> date:
        return self.start - timedelta(days=1)

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end

    def has_ended(self, today: date) -> bool:
        return self.end <= today


def _month_period(year: int, month: int) -> Period:
    return Period(date(year, month, 1), date(year, month, monthrange(year, month)[1]))


def generate_periods(date_from: date, date_to: date, group_by: GroupBy) -> list[Period]:
    periods: list[Period] = []

    if group_by == GroupBy.month:
        cur = date(date_from.year, date_from.month, 1)
        while cur <= date_to:
            periods.append(_month_period(cur.year, cur.month))
            cur = (
                date(cur.year + 1, 1, 1)
                if cur.month == 12
                else date(cur.year, cur.month + 1, 1)
            )

    elif group_by == GroupBy.quarter:
        quarter_start_month = ((date_from.month - 1) // 3) * 3 + 1
        cur = date(date_from.year, quarter_start_month, 1)
        while cur <= date_to:
            end_month = cur.month + 2
            periods.append(
                Period(
                    cur,
                    date(cur.year, end_month, monthrange(cur.year, end_month)[1]),
                )
            )
            cur = (
                date(cur.year + 1, 1, 1)
                if cur.month >= 10
                else date(cur.year, cur.month + 3, 1)
            )

    else:
        cur = date(date_from.year, 1, 1)
        while cur <= date_to:
            periods.append(Period(cur, date(cur.year, 12, 31)))
            cur = date(cur.year + 1, 1, 1)

    return periods


def _period_containing(day: date, group_by: GroupBy) -> Period:
    return generate_periods(day, day, group_by)[0]


def extend_periods(last: Period, count: int, group_by: GroupBy) -> list[Period]:
    periods: list[Period] = []
    cursor = _period_containing(last.start, group_by)
    for _ in range(max(0, count)):
        cursor = _period_containing(cursor.end + timedelta(days=1), group_by)
        periods.append(cursor)
    return periods
