import type { RateCoverage } from '../../../api/analytics'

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
  convertedMode: boolean,
  ownedCurrencyCount: number,
): string[] {
  if (!coverage || coverage.conversion_available) return []
  if (!convertedMode && ownedCurrencyCount <= 1) return []

  return Object.entries(coverage.currencies)
    .filter(([, entry]) => entry.status === 'missing' || entry.status === 'stale')
    .map(([code]) => code)
}
