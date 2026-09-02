import { describe, expect, it } from 'vitest'
import type { SummaryEntry } from '../../../api/analytics'
import {
  balanceSeries,
  chartablePeriods,
  sourcesByPeriod,
  trendBreakdown,
  trendOption,
  trendSeries,
} from './trend'

function entry(overrides: Partial<SummaryEntry> = {}): SummaryEntry {
  return {
    period: '2026-07-01',
    income: 0,
    profit: 0,
    derived_expense: 0,
    avg_income: 0,
    avg_profit: 0,
    avg_expense: 0,
    balances: {},
    balance_change: {},
    opening_capital: {},
    is_bootstrap: false,
    is_measured: true,
    converted_balance: null,
    conversion_missing: null,
    ...overrides,
  }
}

describe('chartablePeriods', () => {
  it('drops the bootstrap period, which opens an account rather than measuring one', () => {
    const rows = [
      entry({ period: '2026-01-01', is_bootstrap: true }),
      entry({ period: '2026-02-01' }),
    ]

    expect(chartablePeriods(rows, new Set()).map((r) => r.period)).toEqual(['2026-02-01'])
  })

  it('leaves a period the forecast covers to the forecast, so a half-finished month is not plotted as a collapse', () => {
    const rows = [entry({ period: '2026-08-01' }), entry({ period: '2026-09-01', income: 0 })]

    expect(chartablePeriods(rows, new Set(['2026-09-01'])).map((r) => r.period)).toEqual([
      '2026-08-01',
    ])
  })
})

describe('balanceSeries', () => {
  it('plots the converted total when converting', () => {
    const rows = [entry({ converted_balance: 900, balances: { USD: 800 } })]

    expect(balanceSeries(rows, 'USD', true)).toEqual([900])
  })

  it('plots the pinned currency when not converting', () => {
    const rows = [entry({ balances: { USD: 800, EUR: 100 } })]

    expect(balanceSeries(rows, 'EUR', false)).toEqual([100])
  })

  it('treats a currency absent from a period as zero, not a gap', () => {
    const rows = [entry({ balances: { USD: 800 } })]

    expect(balanceSeries(rows, 'EUR', false)).toEqual([0])
  })

  it('falls back to the raw balance when conversion produced nothing', () => {
    const rows = [entry({ balances: { USD: 800 } })]

    expect(balanceSeries(rows, 'USD', true)).toEqual([800])
  })
})

describe('trendSeries', () => {
  it('reads the field matching the selected series', () => {
    const rows = [entry({ income: 500, derived_expense: 300, profit: 200 })]

    expect(trendSeries(rows, 'income')).toEqual([500])
    expect(trendSeries(rows, 'expense')).toEqual([300])
    expect(trendSeries(rows, 'profit')).toEqual([200])
  })
})

describe('trendBreakdown', () => {
  it('explains income by source, largest first', () => {
    const rows = [entry({ period: '2026-07-01' })]
    const sources = sourcesByPeriod([
      { period: '2026-07-01', total: 900, sources: { Salary: 700, Freelance: 200 } },
    ])

    expect(trendBreakdown(rows, 'income', sources)).toEqual([
      [
        { label: 'Salary', value: 700 },
        { label: 'Freelance', value: 200 },
      ],
    ])
  })

  it('omits zero-valued sources', () => {
    const rows = [entry({ period: '2026-07-01' })]
    const sources = sourcesByPeriod([
      { period: '2026-07-01', total: 700, sources: { Salary: 700, Bonus: 0 } },
    ])

    expect(trendBreakdown(rows, 'income', sources)[0]).toEqual([
      { label: 'Salary', value: 700 },
    ])
  })

  it('has nothing to explain for a period with no income rows', () => {
    const rows = [entry({ period: '2026-07-01' })]

    expect(trendBreakdown(rows, 'income', new Map())).toEqual([null])
  })

  it('explains profit per currency, ordered by magnitude', () => {
    const rows = [entry({ balance_change: { USD: -500, EUR: 100 } })]

    expect(trendBreakdown(rows, 'profit', new Map())).toEqual([
      [
        { label: 'USD', value: -500, prefix: '' },
        { label: 'EUR', value: 100, prefix: '+' },
      ],
    ])
  })

  it('shows expense as the subtraction it is', () => {
    const rows = [entry({ income: 500, profit: 200 })]

    expect(trendBreakdown(rows, 'expense', new Map())).toEqual([
      [
        { label: 'Income', value: 500 },
        { label: '− Profit', value: 200 },
      ],
    ])
  })

  it('derives no expense breakdown for an unmeasured period', () => {
    const rows = [entry({ income: 500, is_measured: false })]

    expect(trendBreakdown(rows, 'expense', new Map())).toEqual([null])
  })

  it('leaves the balance series without a breakdown', () => {
    expect(trendBreakdown([entry()], 'balance', new Map())).toEqual([null])
  })
})

describe('trendOption', () => {
  it('finds the styling for a series', () => {
    expect(trendOption('expense').label).toBe('Expenses')
  })
})
