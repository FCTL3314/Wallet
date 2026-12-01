import { describe, expect, it } from 'vitest'
import type { ForecastEntry, ForecastPoint } from '../../../api/analytics'
import { buildForecastChartInput, clampHorizon, forecastPoints, horizonLabel, horizonsFor } from './forecast'

function point(value: number, spread = 10): ForecastPoint {
  return { value, low: value - spread, high: value + spread }
}

function entry(period: string): ForecastEntry {
  return {
    period,
    income: point(100),
    profit: point(40),
    derived_expense: point(60),
    balance: point(1000),
  }
}

describe('forecastPoints', () => {
  it('reads the expense key from the derived_expense field', () => {
    expect(forecastPoints([entry('2026-09-01')], 'expense')[0]?.value).toBe(60)
  })

  it('reads the balance key from the balance field', () => {
    expect(forecastPoints([entry('2026-09-01')], 'balance')[0]?.value).toBe(1000)
  })
})

describe('buildForecastChartInput', () => {
  const labels = ['Jun', 'Jul', 'Aug']
  const values = [10, 20, 30]
  const ahead = ['Sep', 'Oct']
  const points = [point(40), point(50)]

  it('lays actual and forecast periods out on one axis', () => {
    expect(buildForecastChartInput(labels, values, ahead, points).labels).toEqual([
      'Jun',
      'Jul',
      'Aug',
      'Sep',
      'Oct',
    ])
  })

  it('leaves the actual line blank over the forecast periods', () => {
    expect(buildForecastChartInput(labels, values, ahead, points).actual).toEqual([
      10,
      20,
      30,
      null,
      null,
    ])
  })

  it('repeats the last actual value so the two lines join up', () => {
    expect(buildForecastChartInput(labels, values, ahead, points).projected).toEqual([
      null,
      null,
      30,
      40,
      50,
    ])
  })

  it('opens the band at zero width on the joining point', () => {
    const input = buildForecastChartInput(labels, values, ahead, points)

    expect(input.bandFloor).toEqual([null, null, 30, 30, 40])
    expect(input.bandHeight).toEqual([null, null, 0, 20, 20])
  })

  it('starts the projection without inventing a last measured point', () => {
    const input = buildForecastChartInput(labels, [10, 20, null], ahead, points)
    expect(input.actual).toEqual([10, 20, null, null, null])
    expect(input.projected).toEqual([null, null, null, 40, 50])
    expect(input.bandFloor[2]).toBeNull()
    expect(input.bandHeight[2]).toBeNull()
  })

  it('marks the boundary at the last actual period', () => {
    expect(buildForecastChartInput(labels, values, ahead, points).boundary).toBe('Aug')
  })

  it('keeps every series the same length as the axis', () => {
    const input = buildForecastChartInput(labels, values, ahead, points)

    for (const series of [input.actual, input.projected, input.bandFloor, input.bandHeight]) {
      expect(series).toHaveLength(input.labels.length)
    }
  })

  it('falls back to the actual series alone when there is nothing to project', () => {
    const input = buildForecastChartInput(labels, values, [], [])

    expect(input.labels).toEqual(labels)
    expect(input.actual).toEqual(values)
    expect(input.boundary).toBeNull()
  })

  it('projects without an anchor when there is no history to join to', () => {
    const input = buildForecastChartInput([], [], ahead, points)

    expect(input.labels).toEqual(ahead)
    expect(input.projected).toEqual([40, 50])
    expect(input.actual).toEqual([null, null])
  })
})

describe('horizons', () => {
  it('offers period counts that make sense for the grouping', () => {
    expect(horizonsFor('month')).toEqual([3, 6, 12])
    expect(horizonsFor('year')).toEqual([1, 2, 3])
  })

  it('labels the horizon in the unit the periods are counted in', () => {
    expect(horizonLabel(6, 'month')).toBe('6M')
    expect(horizonLabel(4, 'quarter')).toBe('4Q')
    expect(horizonLabel(2, 'year')).toBe('2Y')
  })

  it('keeps a horizon the grouping still offers', () => {
    expect(clampHorizon(6, 'month')).toBe(6)
  })

  it('drops a horizon the grouping no longer offers', () => {
    expect(clampHorizon(12, 'year')).toBe(0)
  })
})
