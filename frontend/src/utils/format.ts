export type PeriodGrouping = 'month' | 'quarter' | 'year'

const numberFmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const preciseFmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 8 })
const rateFmt = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 12 })
const compactFmt = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })
const monthFmt = new Intl.DateTimeFormat('en-US', { year: 'numeric', month: 'short' })
const dateFmt = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short', year: 'numeric' })
const dateTimeFmt = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeStyle: 'short' })

export function localDateStr(d: Date = new Date()): string {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

export function fmtAmount(n: number): string {
  const abs = Math.abs(n)
  if (abs > 0 && abs < 1) return preciseFmt.format(n)
  return numberFmt.format(n)
}

export function fmtMoney(n: number, currency?: string | null): string {
  const amount = fmtAmount(n)
  return currency ? `${currency} ${amount}` : amount
}

export function fmtPreciseMoney(n: number, currency?: string | null): string {
  const amount = preciseFmt.format(n)
  return currency ? `${currency} ${amount}` : amount
}

export function fmtSignedMoney(n: number, currency?: string | null): string {
  return `${n >= 0 ? '+' : '−'}${fmtMoney(Math.abs(n), currency)}`
}

export function fmtCompactMoney(n: number, currency?: string | null): string {
  const amount = n !== 0 && Math.abs(n) < 1 ? fmtAmount(n) : compactFmt.format(n)
  return currency ? `${currency} ${amount}` : amount
}

export function fmtPeriod(iso: string, groupBy: PeriodGrouping = 'month'): string {
  const [yearPart, monthPart] = iso.split('-')
  const year = Number(yearPart)
  if (!yearPart || !Number.isFinite(year)) return iso
  if (groupBy === 'year') return String(year)
  const month = Number(monthPart) || 1
  if (groupBy === 'quarter') return `Q${Math.floor((month - 1) / 3) + 1} ${year}`
  return monthFmt.format(new Date(year, month - 1, 1))
}

export function parseDate(iso: string): Date {
  return new Date(/^\d{4}-\d{2}-\d{2}$/.test(iso) ? `${iso}T00:00:00` : iso)
}

export function fmtRate(rate: number): string {
  return rateFmt.format(rate)
}

export function fmtDate(iso: string): string {
  const date = parseDate(iso)
  return Number.isNaN(date.getTime()) ? iso : dateFmt.format(date)
}

export function fmtDateTime(iso: string): string {
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? iso : dateTimeFmt.format(date)
}
