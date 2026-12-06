import { describe, expect, it } from 'vitest'
import {
  convertCurrencyTotals,
  daysSince,
  formatFreshness,
  locationKind,
  previousMonthRange,
  runwayMonths,
} from './overview'

describe('convertCurrencyTotals', () => {
  const currencies = [
    { id: 1, code: 'USD' },
    { id: 2, code: 'EUR' },
    { id: 3, code: 'BYN' },
  ]

  it('converts multi-currency totals sorted by share descending', () => {
    const result = convertCurrencyTotals(
      { USD: 750, EUR: 250 },
      currencies,
      { 2: { rate: '1.0' } },
      'USD',
    )
    expect(result.total).toBe(1000)
    expect(result.missing).toEqual([])
    expect(result.shares.map(item => [item.code, Math.round(item.pct)])).toEqual([
      ['USD', 75],
      ['EUR', 25],
    ])
  })

  it('reports currencies with missing rates and skips zero balances', () => {
    const result = convertCurrencyTotals(
      { USD: 500, EUR: 0, BYN: 300 },
      currencies,
      {},
      'USD',
    )
    expect(result.total).toBe(500)
    expect(result.missing).toEqual(['BYN'])
    expect(result.shares).toHaveLength(1)
  })
})

describe('freshness and runway helpers', () => {
  it('formats elapsed days in plain language', () => {
    expect(daysSince('2026-12-01', '2026-12-06')).toBe(5)
    expect(formatFreshness('2026-12-06', '2026-12-06')).toBe('Today')
    expect(formatFreshness('2026-12-05', '2026-12-06')).toBe('Yesterday')
    expect(formatFreshness('2026-12-01', '2026-12-06')).toBe('5d ago')
    expect(formatFreshness('2025-11-01', '2026-12-06')).toBe('13 mo ago')
  })

  it('computes baseline runway only when both values are positive', () => {
    expect(runwayMonths(10500, 1050)).toBe(10)
    expect(runwayMonths(0, 1000)).toBeNull()
    expect(runwayMonths(5000, 0)).toBeNull()
  })

  it('returns the full previous calendar month across year boundaries', () => {
    expect(previousMonthRange('2026-01-05')).toEqual({
      from: '2025-12-01',
      to: '2025-12-31',
      label: 'Dec 2025',
    })
  })

  it('classifies common location names into icons', () => {
    expect(locationKind('Alfa Bank')).toBe('bank')
    expect(locationKind('Cash')).toBe('cash')
    expect(locationKind('Binance')).toBe('crypto')
    expect(locationKind('Emergency vault')).toBe('savings')
    expect(locationKind('My stash')).toBe('wallet')
  })
})
