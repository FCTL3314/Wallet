import { DONUT_COLORS } from '../../../utils/charts'
import { fmtPeriod, localDateStr, parseDate } from '../../../utils/format'

export interface CurrencyRef {
  id: number
  code: string
}

export interface RateLookupEntry {
  rate: string | null
  status?: string
}

export interface CurrencyShare {
  code: string
  native: number
  converted: number
  pct: number
  color: string
}

export interface ConvertedSummary {
  total: number | null
  shares: CurrencyShare[]
  missing: string[]
}

export function convertCurrencyTotals(
  totals: Record<string, number>,
  currencies: readonly CurrencyRef[],
  rates: Record<number, RateLookupEntry>,
  targetCode: string,
): ConvertedSummary {
  const entries = Object.entries(totals).filter(([, amount]) => Number.isFinite(amount) && amount !== 0)
  if (!entries.length || !targetCode) {
    return { total: null, shares: [], missing: [] }
  }

  const byCode = new Map(currencies.map(currency => [currency.code, currency.id]))
  const convertedItems: { code: string; native: number; converted: number }[] = []
  const missing: string[] = []

  for (const [code, native] of entries) {
    if (code === targetCode) {
      convertedItems.push({ code, native, converted: native })
      continue
    }
    const currencyId = byCode.get(code)
    const rawRate = currencyId !== undefined ? rates[currencyId]?.rate : null
    const numericRate = rawRate !== null && rawRate !== undefined ? Number(rawRate) : Number.NaN
    if (!Number.isFinite(numericRate) || numericRate <= 0) {
      missing.push(code)
      continue
    }
    convertedItems.push({ code, native, converted: native * numericRate })
  }

  convertedItems.sort((a, b) => Math.abs(b.converted) - Math.abs(a.converted))
  const total = convertedItems.reduce((sum, item) => sum + item.converted, 0)
  const positiveSum = convertedItems.reduce((sum, item) => sum + Math.max(0, item.converted), 0)

  const shares: CurrencyShare[] = convertedItems.map((item, index) => ({
    ...item,
    pct: positiveSum > 0 ? Math.max(0, item.converted) / positiveSum * 100 : 0,
    color: DONUT_COLORS[index % DONUT_COLORS.length]!,
  }))

  return {
    total: convertedItems.length ? total : null,
    shares,
    missing,
  }
}

export function daysSince(isoDate: string, todayIso: string): number | null {
  const target = parseDate(isoDate)
  const today = parseDate(todayIso)
  if (Number.isNaN(target.getTime()) || Number.isNaN(today.getTime())) return null
  return Math.round((today.getTime() - target.getTime()) / 86_400_000)
}

export function formatFreshness(isoDate: string, todayIso: string): string {
  const days = daysSince(isoDate, todayIso)
  if (days === null) return isoDate
  if (days <= 0) return 'Today'
  if (days === 1) return 'Yesterday'
  if (days < 45) return `${days}d ago`
  const months = Math.round(days / 30)
  return `${months} mo ago`
}

export function runwayMonths(totalBalance: number | null, monthlyPlan: number | null): number | null {
  if (totalBalance === null || monthlyPlan === null || totalBalance <= 0 || monthlyPlan <= 0) return null
  return totalBalance / monthlyPlan
}

export function previousMonthRange(todayIso: string): { from: string; to: string; label: string } {
  const date = parseDate(todayIso)
  const start = new Date(date.getFullYear(), date.getMonth() - 1, 1)
  const end = new Date(date.getFullYear(), date.getMonth(), 0)
  const from = localDateStr(start)
  return {
    from,
    to: localDateStr(end),
    label: fmtPeriod(from, 'month'),
  }
}

export type LocationKind = 'bank' | 'cash' | 'card' | 'crypto' | 'savings' | 'wallet'

export function locationKind(name: string): LocationKind {
  const lower = name.toLowerCase()
  if (/cash|нал|paper|home|pocket/.test(lower)) return 'cash'
  if (/card|visa|master|карт/.test(lower)) return 'card'
  if (/binance|bybit|okx|coin|crypto|ledger|meta|ton|btc|kraken/.test(lower)) return 'crypto'
  if (/vault|safe|broker|invest|sav|deposit|вклад|сбер|брокер|ibkr|t212/.test(lower)) return 'savings'
  if (/bank|alfa|альфа|revolut|wise|monzo|tinkoff|t-bank|prior|mtb|bnb|belarus|chase|n26|stripe|paypal/.test(lower)) return 'bank'
  return 'wallet'
}
