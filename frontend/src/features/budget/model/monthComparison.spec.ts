import { describe, expect, it } from 'vitest'
import { lastClosedMonth, monthBoundaries } from './monthComparison'

describe('closed month comparison', () => {
  it('uses the exact closing balances of two consecutive months', () => {
    expect(monthBoundaries('2024-02', '2024-04')).toEqual({ opening: '2024-01-31', closing: '2024-02-29' })
    expect(monthBoundaries('2026-01', '2026-01')).toEqual({ opening: '2025-12-31', closing: '2026-01-31' })
  })

  it('excludes incomplete, future and invalid months', () => {
    const last = lastClosedMonth(new Date(2026, 0, 1))
    expect(last).toBe('2025-12')
    for (const month of ['', '2025-13', '2026-01', '2026-02']) {
      expect(monthBoundaries(month, last)).toBeNull()
    }
  })
})
