import type { BalanceGrowth, BalanceGrowthConverted, SummaryEntry } from '../../../api/analytics'
import { fmtAmount } from '../../../utils/format'

export interface HeroGrowth {
  delta: number
  pct: number | null
}

export function heroTotal(
  entry: SummaryEntry | null,
  currencyCode: string | null,
  converted: boolean,
): number | null {
  if (!entry) return null
  const balances = Object.entries(entry.balances)
  if (!balances.length) return null
  if (converted) {
    const holdings = balances.filter(([, amount]) => amount !== 0)
    if (holdings.length && holdings.every(([code]) => entry.conversion_missing?.includes(code))) return null
    if (entry.converted_balance != null) return entry.converted_balance
    if (balances.some(([code]) => code !== currencyCode)) return null
  }
  if (currencyCode) return entry.balances[currencyCode] ?? null
  return balances.length === 1 ? balances[0]![1] : null
}

export interface HeroDigits {
  sign: string
  whole: string
  cents: string
}

export function heroDigits(total: number): HeroDigits {
  const [whole = '0', cents = '00'] = fmtAmount(Math.abs(total)).split('.')
  return {
    sign: total < 0 && (whole !== '0' || Number(cents) > 0) ? '−' : '',
    whole,
    cents,
  }
}

export function heroGrowth(
  converted: boolean,
  convertedGrowth: BalanceGrowthConverted | null,
  perCurrency: BalanceGrowth | null,
  currencyCode: string,
): HeroGrowth | null {
  if (converted) {
    return convertedGrowth?.currency === currencyCode
      ? { delta: convertedGrowth.delta, pct: convertedGrowth.pct }
      : null
  }
  const delta = perCurrency?.delta[currencyCode]
  if (perCurrency && delta != null) {
    return {
      delta,
      pct: perCurrency.pct[currencyCode] ?? null,
    }
  }
  return null
}
