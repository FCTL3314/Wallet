import { localDateStr } from '../../../utils/format'

export function lastClosedMonth(today = new Date()): string {
  return localDateStr(new Date(today.getFullYear(), today.getMonth(), 0)).slice(0, 7)
}

export function monthBoundaries(month: string, lastMonth: string) {
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(month) || month > lastMonth) return null
  const year = Number(month.slice(0, 4))
  const number = Number(month.slice(5))
  if (year < 1000) return null
  return {
    opening: localDateStr(new Date(year, number - 1, 0)),
    closing: localDateStr(new Date(year, number, 0)),
  }
}
