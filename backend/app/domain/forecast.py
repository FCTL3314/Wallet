from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.domain.metrics import PeriodMetrics

MIN_POINTS = 3
MIN_POINTS_FOR_TREND = 5
RECENCY_DECAY = Decimal("0.85")
TREND_DAMPING = Decimal("0.85")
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
class _Fit:
    level: Decimal
    slope: Decimal
    sigma: Decimal
    anchor: int

    def _distance(self, target: int) -> int:
        return max(1, target - self.anchor)

    def at(self, target: int) -> Decimal:
        steps = self._distance(target)
        damped = sum((TREND_DAMPING**i for i in range(1, steps + 1)), ZERO)
        return self.level + self.slope * damped

    def spread(self, target: int) -> Decimal:
        steps = self._distance(target)
        return self.sigma * (Decimal("1") + (steps - 1) * HORIZON_SPREAD).sqrt()


def _fit(observations: list[Observation], with_trend: bool) -> _Fit:
    anchor = max(x for x, _ in observations)
    weights = [RECENCY_DECAY ** (anchor - x) for x, _ in observations]
    total_weight = sum(weights, ZERO)
    mean_x = (
        sum((w * x for w, (x, _) in zip(weights, observations)), ZERO) / total_weight
    )
    mean_y = (
        sum((w * y for w, (_, y) in zip(weights, observations)), ZERO) / total_weight
    )

    slope = ZERO
    if with_trend:
        covariance = sum(
            (
                w * (x - mean_x) * (y - mean_y)
                for w, (x, y) in zip(weights, observations)
            ),
            ZERO,
        )
        variance = sum(
            (w * (x - mean_x) ** 2 for w, (x, _) in zip(weights, observations)), ZERO
        )
        if variance:
            slope = covariance / variance

    intercept = mean_y - slope * mean_x
    residuals = [y - (intercept + slope * x) for x, y in observations]
    dof = max(1, len(observations) - (2 if with_trend else 1))
    sigma = (sum((r * r for r in residuals), ZERO) / dof).sqrt()

    return _Fit(
        level=intercept + slope * anchor, slope=slope, sigma=sigma, anchor=anchor
    )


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


def forecast_history(
    history: list[PeriodMetrics], today: date
) -> tuple[list[Observation], list[Observation]]:
    settled = [
        (index, metrics)
        for index, metrics in enumerate(history)
        if not metrics.is_bootstrap and metrics.period.end <= today
    ]
    while settled and not _was_recorded(settled[-1][1]):
        settled.pop()
    return (
        [(index, metrics.income) for index, metrics in settled],
        [(index, metrics.profit) for index, metrics in settled if metrics.is_measured],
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
