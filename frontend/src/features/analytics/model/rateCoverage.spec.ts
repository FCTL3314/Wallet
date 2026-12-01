import { describe, expect, it } from 'vitest'
import type { RateCoverage, RateCoverageEntry } from '../../../api/analytics'
import { historicalQuoteDate, rateAgeDays, ratesAsOf, unpricedCurrencies } from './rateCoverage'

describe('historicalQuoteDate', () => {
  it('uses the closing day used to convert a completed period', () => {
    expect(historicalQuoteDate('2024-02-01', 'month', '2026-01-01')).toBe('2024-02-29')
    expect(historicalQuoteDate('2025-04-01', 'quarter', '2026-01-01')).toBe('2025-06-30')
    expect(historicalQuoteDate('2025-01-01', 'year', '2026-01-01')).toBe('2025-12-31')
  })

  it('keeps the normal current rate form for open and future periods', () => {
    expect(historicalQuoteDate('2026-04-01', 'quarter', '2026-05-10')).toBeUndefined()
    expect(historicalQuoteDate('2027-01-01', 'year', '2026-05-10')).toBeUndefined()
  })
})

function rate(overrides: Partial<RateCoverageEntry> = {}): RateCoverageEntry {
  return {
    status: 'ok',
    valid_date: '2026-07-31',
    source: 'exchangerate-api',
    rate: '1.10',
    ...overrides,
  }
}

function coverage(
  currencies: Record<string, RateCoverageEntry>,
  conversion_available = true,
): RateCoverage {
  return { base_currency: 'USD', currencies, conversion_available }
}

describe('ratesAsOf', () => {
  it('reports the newest quote date, which is when pricing was last updated', () => {
    const result = ratesAsOf(
      coverage({
        EUR: rate({ valid_date: '2026-07-20' }),
        GBP: rate({ valid_date: '2026-07-31' }),
      }),
    )

    expect(result).toBe('2026-07-31')
  })

  it('ignores currencies with no quote at all', () => {
    const result = ratesAsOf(
      coverage({
        EUR: rate({ valid_date: '2026-07-20' }),
        BTC: rate({ valid_date: null, status: 'missing' }),
      }),
    )

    expect(result).toBe('2026-07-20')
  })

  it('has nothing to report without coverage data', () => {
    expect(ratesAsOf(null)).toBeNull()
  })

  it('has nothing to report when no currency carries a date', () => {
    expect(ratesAsOf(coverage({ BTC: rate({ valid_date: null }) }))).toBeNull()
  })
})

describe('unpricedCurrencies', () => {
  it('names the currencies that are missing or stale', () => {
    const result = unpricedCurrencies(
      coverage(
        {
          EUR: rate(),
          BTC: rate({ status: 'missing' }),
          GBP: rate({ status: 'stale' }),
        },
        false,
      ),
    )

    expect(result).toEqual(['BTC', 'GBP'])
  })

  it('warns about nothing when conversion is fully covered', () => {
    expect(unpricedCurrencies(coverage({ EUR: rate() }))).toEqual([])
  })
})

describe('rateAgeDays', () => {
  it('counts whole calendar days, not elapsed hours', () => {
    expect(rateAgeDays('2026-08-22', '2026-08-23')).toBe(1)
  })

  it('calls a quote from today fresh', () => {
    expect(rateAgeDays('2026-08-23', '2026-08-23')).toBe(0)
  })

  it('treats a quote dated ahead of the viewer as fresh', () => {
    expect(rateAgeDays('2026-08-24', '2026-08-23')).toBe(0)
  })

  it('counts across a month boundary', () => {
    expect(rateAgeDays('2026-07-30', '2026-08-02')).toBe(3)
  })

  it('has no age without a date', () => {
    expect(rateAgeDays(null)).toBeNull()
  })

  it('has no age for an unparsable date', () => {
    expect(rateAgeDays('not-a-date', '2026-08-23')).toBeNull()
  })
})
