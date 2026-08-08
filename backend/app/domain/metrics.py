from dataclasses import dataclass, field
from decimal import Decimal

from app.domain.balances import (
    AccountBalance,
    split_balance_movement,
    totals_by_currency,
)
from app.domain.money import MoneyConverter
from app.domain.periods import Period


@dataclass(frozen=True)
class PeriodMetrics:
    period: Period
    income: Decimal
    profit: Decimal
    derived_expense: Decimal
    balances: dict[str, Decimal]
    balance_change: dict[str, Decimal]
    opening_capital: dict[str, Decimal]
    income_by_currency: dict[str, Decimal]
    is_bootstrap: bool
    is_measured: bool
    converted_balance: Decimal | None
    conversion_missing: list[str]

    @property
    def label(self) -> str:
        return self.period.label


def compute_period_metrics(
    period: Period,
    prev_accounts: dict[int, AccountBalance],
    cur_accounts: dict[int, AccountBalance],
    income_by_currency: dict[str, Decimal],
    remeasured_accounts: set[int],
    converter: MoneyConverter,
) -> PeriodMetrics:
    balances = totals_by_currency(cur_accounts)
    balance_change, opening_capital = split_balance_movement(
        prev_accounts, cur_accounts
    )

    income_result = converter.collapse_detailed(income_by_currency, period.end)
    profit_result = converter.collapse_detailed(balance_change, period.end)

    is_bootstrap = not prev_accounts and bool(cur_accounts)
    is_measured = bool(remeasured_accounts & set(prev_accounts))

    derived_expense = (
        max(Decimal("0"), income_result.value - profit_result.value)
        if is_measured
        else Decimal("0")
    )

    converted_balance: Decimal | None = None
    conversion_missing: list[str] = []
    if converter.converting:
        balance_result = converter.collapse_detailed(balances, period.end)
        converted_balance = balance_result.value
        conversion_missing = sorted(
            set(balance_result.missing)
            | set(income_result.missing)
            | set(profit_result.missing)
        )

    return PeriodMetrics(
        period=period,
        income=income_result.value,
        profit=profit_result.value,
        derived_expense=derived_expense,
        balances=balances,
        balance_change=balance_change,
        opening_capital=opening_capital,
        income_by_currency=income_by_currency,
        is_bootstrap=is_bootstrap,
        is_measured=is_measured,
        converted_balance=converted_balance,
        conversion_missing=conversion_missing,
    )


def pct_change(new: Decimal, old: Decimal) -> Decimal | None:
    if old == 0:
        return None
    return ((new - old) / old * 100).quantize(Decimal("0.01"))


def average(total: Decimal, count: int) -> Decimal:
    if count == 0:
        return Decimal("0")
    return (total / count).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class ActivePeriod:
    label: str
    income: Decimal
    profit: Decimal


@dataclass
class MetricAccumulator:
    total_income: Decimal = Decimal("0")
    income_count: int = 0
    accountable_income: Decimal = Decimal("0")
    accountable_profit: Decimal = Decimal("0")
    accountable_expense: Decimal = Decimal("0")
    accountable_count: int = 0
    income_active_periods: list[ActivePeriod] = field(default_factory=list)
    profit_active_periods: list[ActivePeriod] = field(default_factory=list)

    def add(self, metrics: PeriodMetrics) -> None:
        self.total_income += metrics.income
        entry = ActivePeriod(metrics.label, metrics.income, metrics.profit)

        if metrics.income > 0:
            self.income_count += 1
            self.income_active_periods.append(entry)

        if not metrics.is_measured:
            return

        self.accountable_income += metrics.income
        self.accountable_profit += metrics.profit
        self.accountable_expense += metrics.derived_expense
        self.accountable_count += 1
        if metrics.income > 0 or metrics.profit != 0:
            self.profit_active_periods.append(entry)

    @property
    def avg_income(self) -> Decimal:
        return average(self.accountable_income, self.accountable_count)

    @property
    def avg_profit(self) -> Decimal:
        return average(self.accountable_profit, self.accountable_count)

    @property
    def avg_expense(self) -> Decimal:
        return average(self.accountable_expense, self.accountable_count)


@dataclass(frozen=True)
class GrowthStat:
    delta: Decimal
    pct: Decimal | None
    from_period: str
    to_period: str


def growth_stat(
    active_periods: list[ActivePeriod], attribute: str
) -> GrowthStat | None:
    if len(active_periods) < 2:
        return None

    first, last = active_periods[0], active_periods[-1]
    old, new = getattr(first, attribute), getattr(last, attribute)
    return GrowthStat(
        delta=new - old,
        pct=pct_change(new, old),
        from_period=first.label,
        to_period=last.label,
    )
