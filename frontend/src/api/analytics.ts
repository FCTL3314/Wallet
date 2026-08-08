import api from './client'

export type GroupBy = 'month' | 'quarter' | 'year'

export interface SummaryEntry {
  period: string
  income: number
  profit: number
  derived_expense: number
  avg_income: number
  avg_profit: number
  avg_expense: number
  balances: Record<string, number>
  balance_change: Record<string, number>
  /** Balance brought in by accounts tracked for the first time in this period. */
  opening_capital: Record<string, number>
  is_bootstrap?: boolean
  /** False when the balance was only carried forward, so profit is unknown rather than zero. */
  is_measured: boolean
  converted_balance?: number
  /** Currencies left out of converted_balance because no rate was available. */
  conversion_missing?: string[]
}

export interface GrowthStat {
  delta: number
  pct: number | null
  from_period: string
  to_period: string
}

export interface BalanceGrowth {
  delta: Record<string, number>
  pct: Record<string, number | null>
}

export interface BalanceGrowthConverted {
  delta: number
  pct: number | null
  currency: string
}

export interface SummaryStats {
  income_growth: GrowthStat | null
  profit_growth: GrowthStat | null
  balance_growth: BalanceGrowth
  balance_growth_converted: BalanceGrowthConverted | null
  total_income: number
  total_profit: number
  total_expense: number
  avg_income: number
  avg_profit: number
  avg_expense: number
  /** Periods where profit could actually be measured — the denominator of every average. */
  accountable_period_count: number
  income_period_count: number
}

export interface RateCoverageEntry {
  status: 'ok' | 'stale' | 'missing'
  valid_date: string | null
  source: string
  rate: string | null
}

export interface RateCoverage {
  base_currency: string
  currencies: Record<string, RateCoverageEntry>
  conversion_available: boolean
}

export interface SummaryResponse {
  periods: SummaryEntry[]
  stats: SummaryStats | null
  rate_coverage: RateCoverage | null
}

export interface IncomeBySourceEntry {
  period: string
  total: number
  sources: Record<string, number>
}

export interface IncomeBySourceResponse {
  periods: IncomeBySourceEntry[]
  /** Per-source totals across the whole range, summed by the backend. */
  totals: Record<string, number>
  total: number
}

export interface BalanceByStorageAccount {
  name: string
  currency: string
  amount: number
}

export interface BalanceByStorageEntry {
  period: string
  accounts: BalanceByStorageAccount[]
  totals: Record<string, number>
}

export interface ExpenseTemplateItem {
  id: number
  name: string
  budgeted_amount: number
  tags: string[]
}

export interface ExpenseTemplate {
  items: ExpenseTemplateItem[]
  total: number
}

export interface SnapshotRef {
  /** Period boundary this balance belongs to, not the snapshot's own date. */
  date: string
  amount: number
  /** Date of the snapshot the amount was carried forward from. */
  measured_on: string
}

export interface ExplainAccount {
  account_id: number
  label: string
  currency: string
  /** Null when the account had no snapshot before this period. */
  opening: SnapshotRef | null
  closing: SnapshotRef | null
  delta: number
  is_opening_capital: boolean
  remeasured_in_period: boolean
}

export interface ExplainIncomeTx {
  id: number
  date: string
  amount: number
  currency: string
  source: string
  account: string
  description: string | null
}

export interface ExplainRate {
  rate: number | null
  source: string
  valid_date: string | null
  status: 'ok' | 'stale' | 'missing'
}

export interface PeriodExplain {
  period: string
  period_start: string
  period_end: string
  is_bootstrap: boolean
  is_measured: boolean
  currency: string | null
  accounts: ExplainAccount[]
  income_transactions: ExplainIncomeTx[]
  income_by_currency: Record<string, number>
  balance_change: Record<string, number>
  opening_capital: Record<string, number>
  balances: Record<string, number>
  income: number
  profit: number
  derived_expense: number
  conversion_missing: string[]
  rates: Record<string, ExplainRate>
}

export interface ExplainParams {
  period: string
  group_by?: GroupBy
  currency_id?: number
  convert_to?: string
}

export interface AnalyticsParams {
  date_from: string
  date_to: string
  group_by?: GroupBy
  currency_id?: number
  convert_to?: string
}

export interface BalanceBreakdownItem {
  account_id: number
  account_label: string
  currency: string
  latest_snapshot_date: string
  latest_snapshot_amount: number
}

export interface BalanceBreakdown {
  accounts: BalanceBreakdownItem[]
  /** Per-currency sum of the accounts above, totalled by the backend. */
  totals: Record<string, number>
}

export interface DateRange {
  min_date: string | null
  max_date: string | null
}

export interface SnapshotTimelineRow {
  account_id: number
  label: string
  currency: string
  amount: number
  delta: number
  /** True when this account was tracked for the first time on this date. */
  is_opening_capital: boolean
  /** Null when the amount was carried forward rather than recorded on this date. */
  snapshot_id: number | null
  since: string
}

export interface SnapshotTimelineCurrency {
  code: string
  total: number
  /** Movement of already-tracked accounts — null when there is no earlier entry. */
  delta: number | null
  delta_pct: number | null
  /** Balance brought in by accounts tracked for the first time on this date. */
  opening_capital: number | null
}

export interface SnapshotTimelineEntry {
  date: string
  rows: SnapshotTimelineRow[]
  currencies: SnapshotTimelineCurrency[]
  captured_count: number
  locations: string[]
}

export interface SnapshotTimelineParams {
  date_from: string
  date_to: string
}

export const analyticsApi = {
  summary: (params: AnalyticsParams) => api.get<SummaryResponse>('/analytics/summary', { params }),
  summaryExplain: (params: ExplainParams) =>
    api.get<PeriodExplain>('/analytics/summary/explain', { params }),
  incomeBySource: (params: AnalyticsParams) =>
    api.get<IncomeBySourceResponse>('/analytics/income-by-source', { params }),
  balanceByStorage: (params: AnalyticsParams) =>
    api.get<BalanceByStorageEntry[]>('/analytics/balance-by-storage', { params }),
  snapshotTimeline: (params: SnapshotTimelineParams) =>
    api.get<SnapshotTimelineEntry[]>('/analytics/snapshot-timeline', { params }),
  expenseTemplate: () => api.get<ExpenseTemplate>('/analytics/expense-template'),
  balanceBreakdown: () => api.get<BalanceBreakdown>('/analytics/balance-breakdown'),
  dateRange: () => api.get<DateRange>('/analytics/date-range'),
}
