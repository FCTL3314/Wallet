import api from './client'
import type { BudgetHistory, BudgetHistoryParams } from '../types/budget'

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
  opening_capital: Record<string, number>
  is_bootstrap: boolean
  is_measured: boolean
  converted_balance: number | null
  conversion_missing: string[] | null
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

export interface ForecastPoint {
  value: number
  low: number
  high: number
}

export interface ForecastEntry {
  period: string
  income: ForecastPoint
  profit: ForecastPoint
  derived_expense: ForecastPoint
  balance: ForecastPoint
}

export interface Forecast {
  periods: ForecastEntry[]
  method: 'trend' | 'level'
  history_points: { income: number; profit: number }
  currency: string | null
}

export interface SummaryResponse {
  periods: SummaryEntry[]
  stats: SummaryStats | null
  rate_coverage: RateCoverage | null
  forecast: Forecast | null
}

export interface IncomeBySourceEntry {
  period: string
  total: number
  sources: Record<string, number>
}

export interface IncomeBySourceResponse {
  periods: IncomeBySourceEntry[]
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
  currency_code: string | null
  tags: string[]
}

export interface PlanTotals {
  total: number | null
  totals: Record<string, number>
  unassigned_amount: number
  missing_rates: string[]
}

export interface TagPlan extends PlanTotals {
  tag: string | null
  count: number
  category_ids: number[]
}

export interface ExpenseTemplate extends PlanTotals {
  items: ExpenseTemplateItem[]
  currency: string | null
  as_of: string
  by_tag: TagPlan[]
  stale_rates: string[]
}

export interface ExpenseTemplateParams {
  convert_to?: string
  as_of?: string
}

export interface SnapshotRef {
  date: string
  amount: number
  measured_on: string
}

export interface ExplainAccount {
  account_id: number
  label: string
  currency: string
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
  forecast?: number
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
  amount_text: string
  delta: number
  is_opening_capital: boolean
  snapshot_id: number | null
  since: string
}

export interface SnapshotTimelineCurrency {
  code: string
  total: number
  delta: number | null
  delta_pct: number | null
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
  expenseTemplate: (params?: ExpenseTemplateParams) => api.get<ExpenseTemplate>('/analytics/expense-template', { params }),
  budgetHistory: (params: BudgetHistoryParams) => api.get<BudgetHistory>('/analytics/budget-history', { params }),
  balanceBreakdown: () => api.get<BalanceBreakdown>('/analytics/balance-breakdown'),
  dateRange: () => api.get<DateRange>('/analytics/date-range'),
}
