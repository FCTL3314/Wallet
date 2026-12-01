import type { GroupBy, RateCoverage } from '../../../api/analytics'
import { localDateStr, parseDate } from '../../../utils/format'

export function historicalQuoteDate(period: string, group: GroupBy, today = localDateStr()): string | undefined {
  const start = parseDate(period)
  const months = { month: 1, quarter: 3, year: 12 }[group]
  const end = localDateStr(new Date(start.getFullYear(), start.getMonth() + months, 0))
  return end < today ? end : undefined
}

export function ratesAsOf(coverage: RateCoverage | null): string | null {
  if (!coverage) return null

  let newest: string | null = null
  for (const entry of Object.values(coverage.currencies)) {
    if (entry.valid_date && (!newest || entry.valid_date > newest)) {
      newest = entry.valid_date
    }
  }
  return newest
}

export function unpricedCurrencies(
  coverage: RateCoverage | null,
): string[] {
  if (!coverage || coverage.conversion_available) return []

  return Object.entries(coverage.currencies)
    .filter(([, entry]) => entry.status === 'missing' || entry.status === 'stale')
    .map(([code]) => code)
}

export function rateAgeDays(asOf: string | null, today: string = localDateStr()): number | null {
  if (!asOf) return null

  const quoted = Date.parse(`${asOf}T00:00:00`)
  const current = Date.parse(`${today}T00:00:00`)
  if (Number.isNaN(quoted) || Number.isNaN(current)) return null

  return Math.max(0, Math.round((current - quoted) / 86400000))
}
