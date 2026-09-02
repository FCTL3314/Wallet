from datetime import date
from decimal import Decimal

from app.application.analytics.converter import ConverterFactory
from app.application.ports import BalanceRepository, IncomeRepository
from app.domain.balances import totals_by_currency
from app.domain.forecast import (
    ForecastMetrics,
    ForecastPoint,
    build_forecast,
    forecast_basis,
)
from app.domain.metrics import (
    GrowthStat,
    MetricAccumulator,
    PeriodMetrics,
    compute_period_metrics,
    growth_stat,
    pct_change,
)
from app.domain.money import MoneyConverter
from app.domain.periods import (
    GroupBy,
    Period,
    extend_periods,
    generate_periods,
)


def _growth_dict(stat: GrowthStat | None) -> dict | None:
    if stat is None:
        return None
    return {
        "delta": stat.delta,
        "pct": stat.pct,
        "from_period": stat.from_period,
        "to_period": stat.to_period,
    }


def _row(
    metrics: PeriodMetrics, accumulator: MetricAccumulator, converting: bool
) -> dict:
    row = {
        "period": metrics.label,
        "income": metrics.income,
        "profit": metrics.profit,
        "derived_expense": metrics.derived_expense,
        "balances": metrics.balances,
        "balance_change": metrics.balance_change,
        "opening_capital": metrics.opening_capital,
        "is_bootstrap": metrics.is_bootstrap,
        "is_measured": metrics.is_measured,
        "avg_income": accumulator.avg_income,
        "avg_profit": accumulator.avg_profit,
        "avg_expense": accumulator.avg_expense,
    }
    if converting:
        row["converted_balance"] = metrics.converted_balance
        row["conversion_missing"] = metrics.conversion_missing
    return row


class SummaryUseCase:
    def __init__(
        self,
        balances: BalanceRepository,
        income: IncomeRepository,
        converters: ConverterFactory,
    ) -> None:
        self._balances = balances
        self._income = income
        self._converters = converters

    async def execute(
        self,
        user_id: int,
        date_from: date,
        date_to: date,
        group_by: GroupBy,
        currency_id: int | None = None,
        convert_to: str | None = None,
        horizon: int = 0,
        today: date | None = None,
    ) -> dict:
        periods = generate_periods(date_from, date_to, group_by)
        if not periods:
            return {
                "periods": [],
                "stats": None,
                "rate_coverage": None,
                "forecast": None,
            }

        range_start, range_end = periods[0].start, periods[-1].end
        period_ends = [p.end for p in periods]

        converter = await self._converters.build(
            user_id, convert_to, period_ends, currency_id
        )
        income = await self._income.matrix(
            user_id, range_start, range_end, group_by, currency_id
        )

        prev_end = periods[0].previous_end
        timeline = await self._balances.timeline(
            user_id, [prev_end, *period_ends], currency_id
        )

        prev_accounts = timeline.balances_at(prev_end)
        initial_balances = totals_by_currency(prev_accounts)

        accumulator = MetricAccumulator()
        rows: list[dict] = []
        history: list[PeriodMetrics] = []
        last_balances: dict[str, Decimal] = {}

        for period in periods:
            cur_accounts = timeline.balances_at(period.end)
            metrics = compute_period_metrics(
                period=period,
                prev_accounts=prev_accounts,
                cur_accounts=cur_accounts,
                income_by_currency=income.by_currency(period.label),
                remeasured_accounts=timeline.remeasured_accounts(
                    period.start, period.end
                ),
                converter=converter,
            )
            accumulator.add(metrics)
            rows.append(_row(metrics, accumulator, converter.converting))
            history.append(metrics)

            prev_accounts = cur_accounts
            last_balances = metrics.balances

        rate_coverage = (
            await self._converters.coverage(user_id, converter.target)
            if converter.target is not None
            else None
        )

        return {
            "periods": rows,
            "stats": _build_stats(
                accumulator, initial_balances, last_balances, converter, range_end
            ),
            "rate_coverage": rate_coverage,
            "forecast": _build_forecast(
                history=history,
                converter=converter,
                group_by=group_by,
                horizon=horizon,
                today=today or date.today(),
            ),
        }


def _point_dict(point: ForecastPoint) -> dict:
    return {"value": point.value, "low": point.low, "high": point.high}


def _forecast_row(period: Period, metrics: ForecastMetrics) -> dict:
    return {
        "period": period.label,
        "income": _point_dict(metrics.income),
        "profit": _point_dict(metrics.profit),
        "derived_expense": _point_dict(metrics.derived_expense),
        "balance": _point_dict(metrics.balance),
    }


def _build_forecast(
    history: list[PeriodMetrics],
    converter: MoneyConverter,
    group_by: GroupBy,
    horizon: int,
    today: date,
) -> dict | None:
    if horizon <= 0 or not history:
        return None

    basis = forecast_basis(history, today)
    if basis is None:
        return None

    settled = history[basis.origin]
    anchor = converter.collapse(settled.balances, settled.period.end)

    forecast = build_forecast(basis.income, basis.profit, anchor, basis.origin, horizon)
    if forecast is None:
        return None

    ahead = extend_periods(settled.period, horizon, group_by)
    return {
        "periods": [
            _forecast_row(period, metrics)
            for period, metrics in zip(ahead, forecast.metrics)
        ],
        "method": forecast.method,
        "history_points": {
            "income": forecast.income_points,
            "profit": forecast.profit_points,
        },
        "currency": converter.target,
    }


def _build_stats(
    accumulator: MetricAccumulator,
    initial_balances: dict[str, Decimal],
    last_balances: dict[str, Decimal],
    converter: MoneyConverter,
    range_end: date,
) -> dict:
    balance_growth_delta: dict[str, Decimal] = {}
    balance_growth_pct: dict[str, Decimal | None] = {}
    for code in set(last_balances) | set(initial_balances):
        final = last_balances.get(code, Decimal("0"))
        initial = initial_balances.get(code, Decimal("0"))
        balance_growth_delta[code] = final - initial
        balance_growth_pct[code] = pct_change(final, initial)

    balance_growth_converted = None
    if converter.converting:
        initial_total = converter.collapse(initial_balances, range_end)
        final_total = converter.collapse(last_balances, range_end)
        balance_growth_converted = {
            "delta": final_total - initial_total,
            "pct": pct_change(final_total, initial_total),
            "currency": converter.target,
        }

    return {
        "income_growth": _growth_dict(
            growth_stat(accumulator.income_active_periods, "income")
        ),
        "profit_growth": _growth_dict(
            growth_stat(accumulator.profit_active_periods, "profit")
        ),
        "balance_growth": {
            "delta": balance_growth_delta,
            "pct": balance_growth_pct,
        },
        "balance_growth_converted": balance_growth_converted,
        "total_income": accumulator.total_income,
        "total_profit": accumulator.accountable_profit,
        "total_expense": accumulator.accountable_expense,
        "avg_income": accumulator.avg_income,
        "avg_profit": accumulator.avg_profit,
        "avg_expense": accumulator.avg_expense,
        "accountable_period_count": accumulator.accountable_count,
        "income_period_count": accumulator.income_count,
    }
