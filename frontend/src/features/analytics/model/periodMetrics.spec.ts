import { describe, expect, it } from 'vitest'
import type { SummaryEntry } from '../../../api/analytics'
import { periodMetrics, summaryMetrics } from './periodMetrics'

const quarter: SummaryEntry = {
  period: '2026-01-01',
  income: 100,
  profit: 0,
  derived_expense: 100,
  avg_income: 100,
  avg_profit: 0,
  avg_expense: 100,
  balances: { USD: 8555, EUR: 0 },
  balance_change: { USD: 8555, EUR: 0 },
  opening_capital: {},
  is_bootstrap: false,
  is_measured: true,
  converted_balance: 0,
  conversion_missing: ['USD'],
}

describe('periodMetrics', () => {
  it('leaves unpriced growth and expenses unavailable when the API reports zero profit', () => {
    expect(periodMetrics({ ...quarter, income_by_currency: { EUR: 100 } })).toEqual({
      income: 100, profit: null, expense: null,
    })
  })

  it('also masks a partially priced movement or income', () => {
    expect(periodMetrics({
      ...quarter, profit: 10, balance_change: { USD: 8555, EUR: 10 },
      income_by_currency: { USD: 20, EUR: 100 },
    })).toEqual({ income: null, profit: null, expense: null })
  })

  it('preserves a measured zero when the unpriced currency only has a carried balance', () => {
    expect(periodMetrics({
      ...quarter, balance_change: { USD: 0 }, income_by_currency: { EUR: 100 },
    })).toEqual({ income: 100, profit: 0, expense: 100 })
  })

  it('distinguishes an empty income ledger from a summary without source currencies', () => {
    const row = { ...quarter, income: 0, balance_change: {}, derived_expense: 0 }
    expect(periodMetrics(row)).toEqual({ income: null, profit: 0, expense: null })
    expect(periodMetrics(row, false)).toEqual({ income: 0, profit: 0, expense: 0 })
  })
})

describe('summaryMetrics', () => {
  it('propagates unavailable amounts through the corresponding cumulative averages', () => {
    const rows = [
      { ...quarter, is_measured: false },
      { ...quarter, period: '2026-02-01', conversion_missing: null },
      { ...quarter, period: '2026-03-01', income: 0 },
      { ...quarter, period: '2026-04-01', conversion_missing: null, avg_income: 75 },
    ]
    const metrics = summaryMetrics(rows, new Map([['2026-01-01', { Salary: 100 }]]))
    expect(metrics.map(row => [row.avgIncome, row.avgProfit, row.avgExpense])).toEqual([
      [null, null, null],
      [100, 0, 100],
      [100, null, null],
      [75, null, null],
    ])
    expect(metrics[2]?.metrics).toEqual({ income: 0, profit: null, expense: null })
  })
})
