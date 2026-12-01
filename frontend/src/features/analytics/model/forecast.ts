import type { ForecastEntry, ForecastPoint, GroupBy } from '../../../api/analytics'
import type { ForecastChartInput } from '../../../utils/charts'
import type { TrendKey } from './trend'

const HORIZONS_BY_GROUPING: Record<GroupBy, number[]> = {
  month: [3, 6, 12],
  quarter: [2, 4, 8],
  year: [1, 2, 3],
}

const UNIT_BY_GROUPING: Record<GroupBy, string> = {
  month: 'M',
  quarter: 'Q',
  year: 'Y',
}

export function horizonsFor(groupBy: GroupBy): number[] {
  return HORIZONS_BY_GROUPING[groupBy]
}

export function horizonLabel(horizon: number, groupBy: GroupBy): string {
  return `${horizon}${UNIT_BY_GROUPING[groupBy]}`
}

export function clampHorizon(horizon: number, groupBy: GroupBy): number {
  return horizonsFor(groupBy).includes(horizon) ? horizon : 0
}

const FIELD_BY_KEY: Record<TrendKey, Exclude<keyof ForecastEntry, 'period'>> = {
  balance: 'balance',
  income: 'income',
  expense: 'derived_expense',
  profit: 'profit',
}

export function forecastPoints(entries: ForecastEntry[], key: TrendKey): ForecastPoint[] {
  return entries.map((entry) => entry[FIELD_BY_KEY[key]])
}

export function projectedPeriods(entries: ForecastEntry[]): Set<string> {
  return new Set(entries.map((entry) => entry.period))
}

function gap(length: number): (number | null)[] {
  return Array.from({ length }, () => null)
}

export function buildForecastChartInput(
  actualLabels: string[],
  actualValues: (number | null)[],
  forecastLabels: string[],
  points: ForecastPoint[],
): ForecastChartInput {
  const empty = {
    labels: actualLabels,
    actual: [...actualValues],
    projected: gap(actualValues.length),
    bandFloor: gap(actualValues.length),
    bandHeight: gap(actualValues.length),
    boundary: null,
  }
  if (!points.length) return empty

  const lead = gap(actualValues.length)
  const bandLead = gap(actualValues.length)
  const last = actualValues.length - 1
  const anchor = actualValues[last]
  if (anchor != null) {
    lead[last] = anchor
    bandLead[last] = 0
  }

  return {
    labels: [...actualLabels, ...forecastLabels],
    actual: [...actualValues, ...gap(points.length)],
    projected: [...lead, ...points.map((point) => point.value)],
    bandFloor: [...lead, ...points.map((point) => point.low)],
    bandHeight: [
      ...bandLead,
      ...points.map((point) => point.high - point.low),
    ],
    boundary: actualLabels[actualLabels.length - 1] ?? null,
  }
}
