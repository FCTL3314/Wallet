import { describe, expect, it } from 'vitest'
import {
  fmtAmount,
  fmtCompactMoney,
  fmtDate,
  fmtDateTime,
  fmtMoney,
  fmtPeriod,
  fmtRate,
  fmtSignedMoney,
  localDateStr,
} from './format'

describe('fmtAmount', () => {
  it('renders money with two decimals', () => {
    expect(fmtAmount(1234.5)).toBe('1,234.50')
  })

  it('keeps sub-unit crypto balances visible instead of rounding them to 0.00', () => {
    expect(fmtAmount(0.00031234)).toBe('0.00031234')
  })

  it('treats zero as money, not as a sub-unit amount', () => {
    expect(fmtAmount(0)).toBe('0.00')
  })

  it('applies the sub-unit rule to negatives by magnitude', () => {
    expect(fmtAmount(-0.5)).toBe('-0.50')
  })
})

describe('fmtMoney', () => {
  it('always carries the currency when one is known', () => {
    expect(fmtMoney(10, 'USD')).toBe('USD 10.00')
  })

  it('falls back to a bare amount only when there is no currency', () => {
    expect(fmtMoney(10, null)).toBe('10.00')
  })
})

describe('fmtSignedMoney', () => {
  it('marks gains with a plus', () => {
    expect(fmtSignedMoney(99.83, 'USD')).toBe('+USD 99.83')
  })

  it('renders losses with a real minus sign and no double negative', () => {
    expect(fmtSignedMoney(-99.83, 'USD')).toBe('−USD 99.83')
  })

  it('counts zero as non-negative', () => {
    expect(fmtSignedMoney(0, 'EUR')).toBe('+EUR 0.00')
  })
})

describe('fmtCompactMoney', () => {
  it('abbreviates the amount but keeps the currency', () => {
    expect(fmtCompactMoney(1_250_000, 'USD')).toBe('USD 1.3M')
  })

  it('distinguishes small balance increments on chart axes', () => {
    expect(fmtCompactMoney(0.00005, 'BTC')).toBe('BTC 0.00005')
  })
})

describe('fmtRate', () => {
  it('shows exchange quotes down to the smallest precision stored by the API', () => {
    expect(fmtRate(0.000000000001)).toBe('0.000000000001')
    expect(fmtRate(1.012345678901)).toBe('1.012345678901')
  })
})

describe('fmtPeriod', () => {
  it('labels a month', () => {
    expect(fmtPeriod('2026-07-01')).toBe('Jul 2026')
  })

  it('labels a quarter by the month that opens it', () => {
    expect(fmtPeriod('2026-07-01', 'quarter')).toBe('Q3 2026')
    expect(fmtPeriod('2026-01-01', 'quarter')).toBe('Q1 2026')
    expect(fmtPeriod('2026-12-01', 'quarter')).toBe('Q4 2026')
  })

  it('labels a year', () => {
    expect(fmtPeriod('2026-07-01', 'year')).toBe('2026')
  })

  it('returns unparseable input unchanged rather than inventing a date', () => {
    expect(fmtPeriod('not-a-date')).toBe('not-a-date')
  })
})

describe('localDateStr', () => {
  it('uses local calendar fields, so a late-evening date does not roll back a day', () => {
    expect(localDateStr(new Date(2026, 0, 1, 23, 30))).toBe('2026-01-01')
  })
})

describe('fmtDate', () => {
  it('preserves the calendar date of a snapshot', () => {
    expect(fmtDate('2026-01-01')).toBe('Jan 1, 2026')
  })

  it('renders an ISO timestamp as a readable day', () => {
    expect(fmtDate('2026-09-02T14:32:00Z')).toMatch(/Sep 2, 2026/)
  })

  it('falls back to the raw value when the timestamp is unusable', () => {
    expect(fmtDate('dev')).toBe('dev')
  })
})

describe('fmtDateTime', () => {
  it('falls back to the raw value when the timestamp is unusable', () => {
    expect(fmtDateTime('')).toBe('')
  })
})
