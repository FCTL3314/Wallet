from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.metrics import PeriodMetrics

MIN_POINTS = 3
MIN_POINTS_FOR_TREND = 5
TREND_DAMPING = Decimal("0.8")
SMOOTHING_GRID = [Decimal(step) / 10 for step in range(1, 10)]
INTERVAL_Z = Decimal("1.28")
HORIZON_SPREAD = Decimal("0.25")
CENTS = Decimal("0.01")
ZERO = Decimal("0")

TREND = "trend"
LEVEL = "level"

Observation = tuple[int, Decimal]


@dataclass(frozen=True)
class ForecastPoint:
    value: Decimal
    low: Decimal
    high: Decimal


@dataclass(frozen=True)
class ForecastMetrics:
    income: ForecastPoint
    profit: ForecastPoint
    derived_expense: ForecastPoint
    balance: ForecastPoint


@dataclass(frozen=True)
class Forecast:
    metrics: list[ForecastMetrics]
    method: str
    income_points: int
    profit_points: int


@dataclass(frozen=True)
class ForecastBasis:
    income: list[Observation]
    profit: list[Observation]
    origin: int


@dataclass(frozen=True)
class _Fit:
    level: Decimal
    trend: Decimal
    sigma: Decimal
    anchor: int

    def at(self, target: int) -> Decimal:
        steps = max(0, target - self.anchor)
        damped = sum((TREND_DAMPING**i for i in range(1, steps + 1)), ZERO)
        return self.level + self.trend * damped

    def spread(self, target: int) -> Decimal:
        steps = max(1, target - self.anchor)
        return self.sigma * (Decimal("1") + (steps - 1) * HORIZON_SPREAD).sqrt()


def _smooth(
    observations: list[Observation], alpha: Decimal, beta: Decimal, seed: Decimal
) -> tuple[Decimal, Decimal, list[Decimal]]:
    observed = dict(observations)
    first, last = observations[0][0], observations[-1][0]
    level, trend = observations[0][1], seed
    errors: list[Decimal] = []

    for position in range(first + 1, last + 1):
        projected = level + TREND_DAMPING * trend
        value = observed.get(position)
        if value is None:
            level, trend = projected, TREND_DAMPING * trend
            continue
        errors.append(value - projected)
        previous = level
        level = alpha * value + (1 - alpha) * projected
        trend = beta * (level - previous) + (1 - beta) * TREND_DAMPING * trend

    return level, trend, errors


def _squared_error(errors: list[Decimal]) -> Decimal:
    return sum((error * error for error in errors), ZERO)


def _fit(observations: list[Observation], with_trend: bool) -> _Fit:
    first, last = observations[0][0], observations[-1][0]
    seed = (
        (observations[-1][1] - observations[0][1]) / (last - first)
        if with_trend
        else ZERO
    )
    trend_rates = SMOOTHING_GRID if with_trend else [ZERO]

    alpha, beta = min(
        ((alpha, beta) for alpha in SMOOTHING_GRID for beta in trend_rates),
        key=lambda rates: _squared_error(_smooth(observations, *rates, seed)[2]),
    )
    level, trend, errors = _smooth(observations, alpha, beta, seed)
    sigma = (_squared_error(errors) / max(1, len(errors) - 1)).sqrt()

    return _Fit(level=level, trend=trend, sigma=sigma, anchor=last)


def _point(
    value: Decimal, sigma: Decimal, floor: Decimal | None = None
) -> ForecastPoint:
    margin = INTERVAL_Z * sigma
    bounds = [value - margin, value, value + margin]
    if floor is not None:
        bounds = [max(floor, bound) for bound in bounds]
    low, mid, high = (bound.quantize(CENTS) for bound in bounds)
    return ForecastPoint(value=mid, low=low, high=high)


def _expense_point(income: ForecastPoint, profit: ForecastPoint) -> ForecastPoint:
    return ForecastPoint(
        value=max(ZERO, income.value - profit.value),
        low=max(ZERO, income.low - profit.high),
        high=max(ZERO, income.high - profit.low),
    )


def _was_recorded(metrics: PeriodMetrics) -> bool:
    return metrics.is_measured or metrics.income != ZERO


def forecast_basis(history: list[PeriodMetrics], today: date) -> ForecastBasis | None:
    ended = [
        (index, metrics)
        for index, metrics in enumerate(history)
        if metrics.period.has_ended(today)
    ]
    if not ended:
        return None

    settled = [(index, metrics) for index, metrics in ended if not metrics.is_bootstrap]
    while settled and not _was_recorded(settled[0][1]):
        settled.pop(0)
    while settled and not _was_recorded(settled[-1][1]):
        settled.pop()

    return ForecastBasis(
        income=[(index, metrics.income) for index, metrics in settled],
        profit=[
            (index, metrics.profit) for index, metrics in settled if metrics.is_measured
        ],
        origin=ended[-1][0],
    )


def build_forecast(
    income: list[Observation],
    profit: list[Observation],
    balance_anchor: Decimal,
    origin: int,
    horizon: int,
) -> Forecast | None:
    if horizon <= 0 or len(income) < MIN_POINTS or len(profit) < MIN_POINTS:
        return None

    with_trend = min(len(income), len(profit)) >= MIN_POINTS_FOR_TREND
    income_fit = _fit(income, with_trend)
    profit_fit = _fit(profit, with_trend)

    metrics: list[ForecastMetrics] = []
    balance = balance_anchor
    balance_variance = ZERO

    for step in range(1, horizon + 1):
        target = origin + step
        profit_value = profit_fit.at(target)
        profit_sigma = profit_fit.spread(target)
        balance += profit_value
        balance_variance += profit_sigma * profit_sigma

        income_point = _point(
            income_fit.at(target), income_fit.spread(target), floor=ZERO
        )
        profit_point = _point(profit_value, profit_sigma)

        metrics.append(
            ForecastMetrics(
                income=income_point,
                profit=profit_point,
                derived_expense=_expense_point(income_point, profit_point),
                balance=_point(balance, balance_variance.sqrt()),
            )
        )

    return Forecast(
        metrics=metrics,
        method=TREND if with_trend else LEVEL,
        income_points=len(income),
        profit_points=len(profit),
    )
