import type { IncomeBySourceEntry, SummaryEntry } from '../../../api/analytics'
import type { TooltipBreakdownRow } from '../../../utils/charts'

export type TrendKey = 'balance' | 'income' | 'expense' | 'profit'

export interface TrendOption {
  key: TrendKey
  label: string
  borderColor: string
  backgroundColor: string
  forecastColor: string
  forecastBand: string
}

export const TREND_OPTIONS: TrendOption[] = [
  { key: 'balance', label: 'Balance', borderColor: '#4aaa80', backgroundColor: 'rgba(74,170,128,0.10)', forecastColor: '#86c9ac', forecastBand: 'rgba(74,170,128,0.13)' },
  { key: 'income', label: 'Income', borderColor: '#4aaa80', backgroundColor: 'rgba(74,170,128,0.10)', forecastColor: '#86c9ac', forecastBand: 'rgba(74,170,128,0.13)' },
  { key: 'expense', label: 'Expenses', borderColor: '#d46878', backgroundColor: 'rgba(212,104,120,0.10)', forecastColor: '#e3919d', forecastBand: 'rgba(212,104,120,0.13)' },
  { key: 'profit', label: 'Profit', borderColor: '#5e8b6e', backgroundColor: 'rgba(94,139,110,0.10)', forecastColor: '#9ab6a4', forecastBand: 'rgba(94,139,110,0.13)' },
]

export function trendOption(key: TrendKey): TrendOption {
  return TREND_OPTIONS.find((option) => option.key === key) ?? TREND_OPTIONS[0]!
}

export function chartablePeriods(
  periods: SummaryEntry[],
  projected: Set<string>,
): SummaryEntry[] {
  return periods.filter((entry) => !entry.is_bootstrap && !projected.has(entry.period))
}

export function sourcesByPeriod(
  entries: IncomeBySourceEntry[],
): Map<string, Record<string, number>> {
  return new Map(entries.map((entry) => [entry.period, entry.sources]))
}

export function balanceSeries(
  entries: SummaryEntry[],
  currencyCode: string | null,
  converted: boolean,
): number[] {
  return entries.map((entry) => {
    if (converted && entry.converted_balance != null) return entry.converted_balance
    if (currencyCode) return entry.balances[currencyCode] ?? 0
    return Object.values(entry.balances)[0] ?? 0
  })
}

const VALUE_BY_KEY: Record<Exclude<TrendKey, 'balance'>, (entry: SummaryEntry) => number> = {
  income: (entry) => entry.income,
  expense: (entry) => entry.derived_expense,
  profit: (entry) => entry.profit,
}

export function trendSeries(
  entries: SummaryEntry[],
  key: Exclude<TrendKey, 'balance'>,
): number[] {
  return entries.map(VALUE_BY_KEY[key])
}

export function trendBreakdown(
  entries: SummaryEntry[],
  key: TrendKey,
  sources: Map<string, Record<string, number>>,
): (TooltipBreakdownRow[] | null)[] {
  return entries.map((entry) => {
    if (key === 'income') return incomeRows(sources.get(entry.period))
    if (key === 'profit') return profitRows(entry)
    if (key === 'expense') return expenseRows(entry)
    return null
  })
}

function incomeRows(sources?: Record<string, number>): TooltipBreakdownRow[] | null {
  if (!sources) return null
  const rows = Object.entries(sources)
    .map(([label, value]) => ({ label, value: Number(value) }))
    .filter((row) => row.value !== 0)
    .sort((a, b) => b.value - a.value)
  return rows.length ? rows : null
}

function profitRows(entry: SummaryEntry): TooltipBreakdownRow[] | null {
  const rows = Object.entries(entry.balance_change ?? {})
    .map(([label, value]) => ({
      label,
      value: Number(value),
      prefix: Number(value) >= 0 ? '+' : '',
    }))
    .filter((row) => row.value !== 0)
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
  return rows.length ? rows : null
}

function expenseRows(entry: SummaryEntry): TooltipBreakdownRow[] | null {
  if (!entry.is_measured) return null
  return [
    { label: 'Income', value: entry.income },
    { label: '− Profit', value: entry.profit },
  ]
}
