import type { IncomeBySourceEntry, SummaryEntry } from '../../../api/analytics'
import type { TooltipBreakdownRow } from '../../../utils/charts'
import { heroTotal } from './hero'
import { periodMetrics } from './periodMetrics'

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
  { key: 'balance', label: 'Balance', borderColor: '#5585c5', backgroundColor: 'rgba(85,133,197,0.12)', forecastColor: '#8ab0e0', forecastBand: 'rgba(85,133,197,0.13)' },
  { key: 'income', label: 'Income', borderColor: '#4aaa80', backgroundColor: 'rgba(74,170,128,0.11)', forecastColor: '#86c9ac', forecastBand: 'rgba(74,170,128,0.13)' },
  { key: 'expense', label: 'Estimated spending', borderColor: '#d46878', backgroundColor: 'rgba(212,104,120,0.11)', forecastColor: '#e3919d', forecastBand: 'rgba(212,104,120,0.13)' },
  { key: 'profit', label: 'Net change', borderColor: '#3fa3b0', backgroundColor: 'rgba(63,163,176,0.11)', forecastColor: '#7fc4cd', forecastBand: 'rgba(63,163,176,0.13)' },
]

export function trendOption(key: TrendKey): TrendOption {
  return TREND_OPTIONS.find((option) => option.key === key) ?? TREND_OPTIONS[0]!
}

export function chartablePeriods(
  periods: SummaryEntry[],
  projected: Set<string>,
): SummaryEntry[] {
  const firstProjection = [...projected].sort()[0]
  return firstProjection ? periods.filter(entry => entry.period < firstProjection) : periods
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
): (number | null)[] {
  return entries.map(entry => heroTotal(entry, currencyCode, converted))
}

export function trendSeries(
  entries: SummaryEntry[],
  key: Exclude<TrendKey, 'balance'>,
  sources?: Map<string, Record<string, number>>,
): (number | null)[] {
  return entries.map(entry => periodMetrics(entry, sources?.has(entry.period))[key])
}

export function trendBreakdown(
  entries: SummaryEntry[],
  key: TrendKey,
  sources: Map<string, Record<string, number>>,
): (TooltipBreakdownRow[] | null)[] {
  return entries.map((entry) => {
    if (key === 'balance' || periodMetrics(entry, sources.has(entry.period))[key] === null) return null
    if (key === 'income') return incomeRows(sources.get(entry.period))
    if (key === 'profit') return profitRows(entry)
    return expenseRows(entry)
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
      currency: label,
      value: Number(value),
      prefix: Number(value) >= 0 ? '+' : '',
    }))
    .filter((row) => row.value !== 0)
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
  return rows.length ? rows : null
}

function expenseRows(entry: SummaryEntry): TooltipBreakdownRow[] | null {
  return [
    { label: 'Income', value: entry.income },
    { label: '− Profit', value: entry.profit },
  ]
}
