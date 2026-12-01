// @vitest-environment node
import { describe, expect, it } from 'vitest'
import * as echarts from 'echarts'
import type { ForecastEntry } from '../../../api/analytics'
import { buildForecastSeries, buildLineChartOption } from '../../../utils/charts'
import { buildForecastChartInput, forecastPoints } from './forecast'
import { trendOption } from './trend'
import type { TrendKey } from './trend'

function entry(period: string, value: number, spread: number): ForecastEntry {
  const point = (v: number) => ({ value: v, low: v - spread, high: v + spread })
  return {
    period,
    income: point(value),
    profit: point(value / 3),
    derived_expense: point(value / 2),
    balance: point(value * 10),
  }
}

function render(key: TrendKey, actual: number[], entries: ForecastEntry[]): string {
  const input = buildForecastChartInput(
    actual.map((_, i) => `A${i}`),
    actual,
    entries.map((e) => e.period),
    forecastPoints(entries, key),
  )
  const style = trendOption(key)
  const chart = echarts.init(null, null, { renderer: 'svg', ssr: true, width: 720, height: 320 })
  chart.setOption(
    buildLineChartOption(
      input.labels,
      input.actual,
      style.label,
      style.borderColor,
      style.backgroundColor,
      'RUB',
      () => {},
      false,
      undefined,
      buildForecastSeries(input, style.label, style.forecastColor, style.forecastBand, false),
    ),
  )
  const svg = chart.renderToSVGString()
  chart.dispose()
  return svg
}

function verticalSpan(svg: string, matcher: (attrs: string) => boolean): [number, number] {
  for (const path of svg.matchAll(/<path([^>]*?)d="([^"]+)"([^>]*?)\/?>/g)) {
    if (!matcher(path[1]! + path[3]!)) continue
    const numbers = [...path[2]!.matchAll(/-?\d+\.?\d*/g)].map((n) => Number(n[0]))
    const ys = numbers.filter((_, i) => i % 2 === 1)
    return [Math.min(...ys), Math.max(...ys)]
  }
  throw new Error('no matching path in the rendered chart')
}

describe('the forecast overlay', () => {
  const entries = [entry('Sep', 140, 12), entry('Oct', 145, 18), entry('Nov', 150, 26)]

  it('draws the projection dashed and in the lighter tint', () => {
    const svg = render('income', [110, 125, 130], entries)

    expect(svg).toContain('stroke-dasharray')
    expect(svg).toContain(trendOption('income').forecastColor)
  })

  it('keeps the actual line in its own colour', () => {
    expect(render('income', [110, 125, 130], entries)).toContain(
      trendOption('income').borderColor,
    )
  })

  it('brackets the projection with the uncertainty band', () => {
    const svg = render('income', [110, 125, 130], entries)

    const [bandTop, bandBottom] = verticalSpan(svg, (a) => a.includes('fill-opacity="0.13"'))
    const [lineTop, lineBottom] = verticalSpan(svg, (a) => a.includes('stroke-dasharray'))

    expect(bandTop).toBeLessThan(lineTop)
    expect(bandBottom).toBeGreaterThan(lineBottom)
  })

  it('keeps the band whole when the lower bound goes negative', () => {
    const wide = [entry('Sep', 10, 400), entry('Oct', 12, 500)]
    const input = buildForecastChartInput(['Jul', 'Aug'], [20, 15], ['Sep', 'Oct'], forecastPoints(wide, 'profit'))

    expect(input.bandFloor.some((v) => v !== null && v < 0)).toBe(true)

    const svg = render('profit', [20, 15], wide)
    const [bandTop, bandBottom] = verticalSpan(svg, (a) => a.includes('fill-opacity="0.13"'))

    expect(bandBottom - bandTop).toBeGreaterThan(50)
  })
})
