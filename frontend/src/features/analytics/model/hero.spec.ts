import { describe, expect, it } from 'vitest'
import type { SummaryEntry } from '../../../api/analytics'
import { heroDigits, heroGrowth, heroTotal } from './hero'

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

describe('heroTotal', () => {
  it('uses the backend total in converted mode', () => {
    const row = entry({ converted_balance: 9000, balances: { USD: 8000, EUR: 900 } })

    expect(heroTotal(row, 'USD', true)).toBe(9000)
  })

  it('shows only the pinned currency when not converting', () => {
    const row = entry({ balances: { USD: 8000, EUR: 900 } })

    expect(heroTotal(row, 'EUR', false)).toBe(900)
  })

  it('falls back to the first balance when the pinned currency holds nothing', () => {
    const row = entry({ balances: { EUR: 900 } })

    expect(heroTotal(row, null, false)).toBe(900)
  })

  it('reports zero rather than crashing when there is no period yet', () => {
    expect(heroTotal(null, 'USD', true)).toBe(0)
  })

  it('reports zero when conversion produced no total', () => {
    expect(heroTotal(entry(), 'USD', true)).toBe(0)
  })
})

describe('heroDigits', () => {
  it('splits an amount into whole units and cents', () => {
    expect(heroDigits(8119.5)).toEqual({ sign: '', whole: 8119, cents: '50' })
  })

  it('pads a single-digit cents value', () => {
    expect(heroDigits(10.05).cents).toBe('05')
  })

  it('marks a real negative with a minus', () => {
    expect(heroDigits(-99.83)).toEqual({ sign: '−', whole: 99, cents: '83' })
  })

  it('does not print a minus for a negative that rounds to zero', () => {
    expect(heroDigits(-0.001)).toEqual({ sign: '', whole: 0, cents: '00' })
  })
})

describe('heroGrowth', () => {
  const converted = { delta: 500, pct: 6.25, currency: 'USD' }
  const perCurrency = { delta: { USD: 300, EUR: -20 }, pct: { USD: 4, EUR: null } }

  it('uses the precomputed pair in converted mode', () => {
    expect(heroGrowth(true, converted, perCurrency, 'USD')).toEqual({
      delta: 500,
      pct: 6.25,
    })
  })

  it('reads the pinned currency when not converting', () => {
    expect(heroGrowth(false, converted, perCurrency, 'EUR')).toEqual({
      delta: -20,
      pct: null,
    })
  })

  it('reports no growth for a currency the range never held', () => {
    expect(heroGrowth(false, null, perCurrency, 'GBP')).toEqual({
      delta: 0,
      pct: null,
    })
  })

  it('returns nothing when there are no stats at all', () => {
    expect(heroGrowth(false, null, null, 'USD')).toBeNull()
  })

  it('falls back to per-currency when converted mode has no converted growth', () => {
    expect(heroGrowth(true, null, perCurrency, 'USD')).toEqual({ delta: 300, pct: 4 })
  })
})
