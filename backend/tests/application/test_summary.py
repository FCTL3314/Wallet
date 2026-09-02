from calendar import monthrange
from datetime import date
from decimal import Decimal

from app.application.analytics.converter import ConverterFactory
from app.application.analytics.summary import SummaryUseCase
from app.domain.balances import AccountBalance, BalanceTimeline
from app.domain.income import IncomeMatrix
from app.domain.periods import GroupBy

USER = 1
ACCOUNT = 1
CURRENCY = "USD"
SETTLED_MONTHS = range(1, 9)


class FakeBalances:
    def __init__(self, snapshots: dict[date, str]) -> None:
        self._snapshots = snapshots

    async def timeline(
        self, user_id: int, at_dates: list[date], currency_id: int | None = None
    ) -> BalanceTimeline:
        measured = sorted(self._snapshots)
        per_date: dict[date, dict[int, AccountBalance]] = {}
        for at in at_dates:
            taken = [day for day in measured if day <= at]
            if not taken:
                continue
            last = taken[-1]
            per_date[at] = {
                ACCOUNT: AccountBalance(
                    currency=CURRENCY,
                    amount=Decimal(self._snapshots[last]),
                    as_of=last,
                    snapshot_id=measured.index(last),
                )
            }
        return BalanceTimeline(per_date=per_date, dates_by_account={ACCOUNT: measured})


class FakeIncome:
    def __init__(self, per_period: dict[str, str]) -> None:
        self._per_period = per_period

    async def matrix(
        self,
        user_id: int,
        date_from: date,
        date_to: date,
        group_by: GroupBy,
        currency_id: int | None = None,
    ) -> IncomeMatrix:
        matrix = IncomeMatrix()
        for period, amount in self._per_period.items():
            matrix.add(period, "Salary", CURRENCY, Decimal(amount))
        return matrix


class FakeCurrencies:
    async def codes(self, user_id: int) -> list[str]:
        return [CURRENCY]


class FakeRates:
    async def for_dates(
        self,
        codes: list[str],
        at_dates: list[date],
        to_code: str,
        user_id: int | None = None,
    ) -> dict:
        return {}

    async def latest(
        self, codes: list[str], to_code: str, user_id: int | None = None
    ) -> dict:
        return {}


def steady_income() -> dict[str, str]:
    return {date(2026, month, 1).isoformat(): "1000" for month in SETTLED_MONTHS}


def monthly_snapshots() -> dict[date, str]:
    return {
        date(2026, month, monthrange(2026, month)[1]): str(10000 + 500 * month)
        for month in SETTLED_MONTHS
    }


async def summary(
    snapshots: dict[date, str],
    today: date,
    horizon: int = 3,
    income: dict[str, str] | None = None,
) -> dict:
    use_case = SummaryUseCase(
        FakeBalances(snapshots),
        FakeIncome(income if income is not None else steady_income()),
        ConverterFactory(FakeCurrencies(), FakeRates()),
    )
    return await use_case.execute(
        USER,
        date(2026, 1, 1),
        today,
        GroupBy.month,
        horizon=horizon,
        today=today,
    )


async def test_the_forecast_covers_the_month_that_has_not_finished_yet() -> None:
    data = await summary(monthly_snapshots(), today=date(2026, 9, 20))

    assert [row["period"] for row in data["forecast"]["periods"]] == [
        "2026-09-01",
        "2026-10-01",
        "2026-11-01",
    ]


async def test_the_forecast_resumes_after_the_last_month_once_it_has_ended() -> None:
    data = await summary(monthly_snapshots(), today=date(2026, 8, 31))

    assert data["forecast"]["periods"][0]["period"] == "2026-09-01"


async def test_a_month_with_nothing_recorded_yet_does_not_drag_the_projection_down() -> (
    None
):
    data = await summary(monthly_snapshots(), today=date(2026, 9, 2))

    projected = data["forecast"]["periods"][0]
    assert data["periods"][-1]["income"] == Decimal("0")
    assert Decimal("900") < projected["income"]["value"] < Decimal("1100")
    assert Decimal("400") < projected["profit"]["value"] < Decimal("600")


async def test_a_snapshot_taken_mid_month_does_not_anchor_the_projection() -> None:
    snapshots = monthly_snapshots() | {date(2026, 9, 15): "999999"}

    data = await summary(snapshots, today=date(2026, 9, 20))

    projected = data["forecast"]["periods"][0]
    assert data["periods"][-1]["balances"][CURRENCY] == Decimal("999999")
    assert projected["profit"]["value"] < Decimal("1000")
    assert (
        projected["balance"]["value"] == Decimal("14000") + projected["profit"]["value"]
    )
