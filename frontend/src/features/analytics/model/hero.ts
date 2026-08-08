import type { BalanceGrowth, BalanceGrowthConverted, SummaryEntry } from '../../../api/analytics'

export interface HeroGrowth {
  delta: number
  pct: number | null
}

export function heroTotal(
  entry: SummaryEntry | null,
  currencyCode: string | null,
  converted: boolean,
): number {
  if (!entry) return 0
  if (converted) return entry.converted_balance ?? 0
  if (currencyCode) return entry.balances[currencyCode] ?? 0
  const [first] = Object.values(entry.balances)
  return first ?? 0
}

export interface HeroDigits {
  sign: string
  whole: number
  cents: string
}

export function heroDigits(total: number): HeroDigits {
  const cents = Math.round(Math.abs(total) * 100)
  return {
    sign: total < 0 && cents > 0 ? '−' : '',
    whole: Math.floor(cents / 100),
    cents: String(cents % 100).padStart(2, '0'),
  }
}

export function heroGrowth(
  converted: boolean,
  convertedGrowth: BalanceGrowthConverted | null,
  perCurrency: BalanceGrowth | null,
  currencyCode: string,
): HeroGrowth | null {
  if (converted && convertedGrowth) {
    return { delta: convertedGrowth.delta, pct: convertedGrowth.pct }
  }
  if (perCurrency && currencyCode) {
    return {
      delta: perCurrency.delta[currencyCode] ?? 0,
      pct: perCurrency.pct[currencyCode] ?? null,
    }
  }
  return null
}
