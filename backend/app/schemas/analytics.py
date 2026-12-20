from datetime import date, datetime

from pydantic import BaseModel

Money = float
PerCurrency = dict[str, float]


class GrowthStatResponse(BaseModel):
    delta: Money
    pct: Money | None
    from_period: str
    to_period: str


class BalanceGrowthResponse(BaseModel):
    delta: PerCurrency
    pct: dict[str, float | None]


class BalanceGrowthConvertedResponse(BaseModel):
    delta: Money
    pct: Money | None
    currency: str


class SummaryStatsResponse(BaseModel):
    income_growth: GrowthStatResponse | None
    profit_growth: GrowthStatResponse | None
    balance_growth: BalanceGrowthResponse
    balance_growth_converted: BalanceGrowthConvertedResponse | None
    total_income: Money
    total_profit: Money
    total_expense: Money
    avg_income: Money
    avg_profit: Money
    avg_expense: Money
    accountable_period_count: int
    income_period_count: int


class SummaryEntryResponse(BaseModel):
    period: str
    income: Money
    profit: Money
    derived_expense: Money
    avg_income: Money
    avg_profit: Money
    avg_expense: Money
    balances: PerCurrency
    balance_change: PerCurrency
    opening_capital: PerCurrency
    is_bootstrap: bool
    is_measured: bool
    converted_balance: Money | None = None
    conversion_missing: list[str] | None = None


class RateCoverageEntryResponse(BaseModel):
    status: str
    valid_date: date | None
    source: str
    rate: str | None


class RateCoverageResponse(BaseModel):
    base_currency: str
    currencies: dict[str, RateCoverageEntryResponse]
    conversion_available: bool


class ForecastPointResponse(BaseModel):
    value: Money
    low: Money
    high: Money


class ForecastEntryResponse(BaseModel):
    period: str
    income: ForecastPointResponse
    profit: ForecastPointResponse
    derived_expense: ForecastPointResponse
    balance: ForecastPointResponse


class ForecastHistoryPointsResponse(BaseModel):
    income: int
    profit: int


class ForecastResponse(BaseModel):
    periods: list[ForecastEntryResponse]
    method: str
    history_points: ForecastHistoryPointsResponse
    currency: str | None


class SummaryResponse(BaseModel):
    periods: list[SummaryEntryResponse]
    stats: SummaryStatsResponse | None
    rate_coverage: RateCoverageResponse | None
    forecast: ForecastResponse | None = None


class BoundaryBalanceResponse(BaseModel):
    date: date
    amount: Money
    measured_on: date


class ExplainAccountResponse(BaseModel):
    account_id: int
    label: str
    currency: str
    opening: BoundaryBalanceResponse | None
    closing: BoundaryBalanceResponse | None
    delta: Money
    is_opening_capital: bool
    remeasured_in_period: bool


class ExplainIncomeTxResponse(BaseModel):
    id: int
    date: date
    amount: Money
    currency: str
    source: str
    account: str
    description: str | None


class ExplainRateResponse(BaseModel):
    rate: Money | None
    source: str
    valid_date: date | None
    status: str


class PeriodExplainResponse(BaseModel):
    period: str
    period_start: date
    period_end: date
    is_bootstrap: bool
    is_measured: bool
    currency: str | None
    accounts: list[ExplainAccountResponse]
    income_transactions: list[ExplainIncomeTxResponse]
    income_by_currency: PerCurrency
    balance_change: PerCurrency
    opening_capital: PerCurrency
    balances: PerCurrency
    income: Money
    profit: Money
    derived_expense: Money
    conversion_missing: list[str]
    rates: dict[str, ExplainRateResponse]


class IncomeBySourceEntryResponse(BaseModel):
    period: str
    total: Money
    sources: PerCurrency


class IncomeBySourceResponse(BaseModel):
    periods: list[IncomeBySourceEntryResponse]
    totals: PerCurrency
    total: Money


class BalanceByStorageAccountResponse(BaseModel):
    name: str
    currency: str
    amount: Money


class BalanceByStorageEntryResponse(BaseModel):
    period: str
    accounts: list[BalanceByStorageAccountResponse]
    totals: PerCurrency


class SnapshotTimelineRowResponse(BaseModel):
    account_id: int
    label: str
    currency: str
    amount: Money
    amount_text: str
    delta: Money
    is_opening_capital: bool
    snapshot_id: int | None
    since: date


class SnapshotTimelineCurrencyResponse(BaseModel):
    code: str
    total: Money
    delta: Money | None
    delta_pct: Money | None
    opening_capital: Money | None


class SnapshotTimelineEntryResponse(BaseModel):
    date: date
    rows: list[SnapshotTimelineRowResponse]
    currencies: list[SnapshotTimelineCurrencyResponse]
    captured_count: int
    locations: list[str]


class ExpenseTemplateItemResponse(BaseModel):
    id: int
    name: str
    budgeted_amount: Money
    currency_code: str | None
    tags: list[str]


class PlanTotalsResponse(BaseModel):
    total: Money | None
    totals: PerCurrency
    unassigned_amount: Money
    missing_rates: list[str]


class TagPlanResponse(PlanTotalsResponse):
    tag: str | None
    count: int
    category_ids: list[int]


class ExpenseTemplateResponse(PlanTotalsResponse):
    items: list[ExpenseTemplateItemResponse]
    without_tax: Money | None
    currency: str | None
    as_of: date
    by_tag: list[TagPlanResponse]
    stale_rates: list[str]


class BudgetValueResponse(BaseModel):
    amount: Money
    currency_code: str | None

    model_config = {"from_attributes": True}


class BudgetCategoryChangeResponse(BaseModel):
    category_id: int
    category_name: str
    before: BudgetValueResponse | None
    after: BudgetValueResponse | None
    currency: str | None
    delta: Money | None
    pct: float | None


class BudgetChangeResponse(BudgetCategoryChangeResponse):
    id: int
    changed_at: datetime
    plan_before: Money | None
    plan_after: Money | None


class BudgetHistoryResponse(BaseModel):
    currency: str | None
    as_of: date
    started_at: datetime | None
    stale_rates: list[str]
    before: PlanTotalsResponse
    after: PlanTotalsResponse
    delta: Money | None
    pct: float | None
    by_category: list[BudgetCategoryChangeResponse]
    changes: list[BudgetChangeResponse]


class BalanceBreakdownItem(BaseModel):
    account_id: int
    account_label: str
    currency: str
    latest_snapshot_date: date
    latest_snapshot_amount: Money


class BalanceBreakdownResponse(BaseModel):
    accounts: list[BalanceBreakdownItem]
    totals: PerCurrency


class DateRangeResponse(BaseModel):
    min_date: date | None
    max_date: date | None
