import { describe, expect, it, vi } from 'vitest'
import { buildDonutChartOption, buildLineChartOption } from './charts'

describe('chart tooltips', () => {
  const point = { dataIndex: 0, axisValue: 'Jul 2026', marker: '', seriesName: 'Profit', value: 110 }

  it('uses the reporting currency for profit and the native currency for account movements', () => {
    const option = buildLineChartOption(
      ['Jul 2026'], [110], 'Profit', 'green', 'transparent', 'USD', vi.fn(), false,
      [[{ label: 'EUR', currency: 'EUR', value: 100, prefix: '+' }]],
    )
    const tooltip = option.tooltip.formatter([point])
    expect(tooltip).toContain('USD 110.00')
    expect(tooltip).toContain('+EUR 100.00')
  })

  it('skips missing measurements and invisible band boundaries when showing forecast values', () => {
    const hover = vi.fn()
    const option = buildLineChartOption(['Jul 2026'], [null], 'Profit', 'green', 'transparent', 'EUR', hover)
    const empty = { ...point, value: null }
    expect(option.tooltip.formatter([empty])).toBe('')
    expect(hover).toHaveBeenLastCalledWith(null)
    const tooltip = option.tooltip.formatter([
      empty,
      { ...point, seriesId: 'forecast-band-floor', value: 90 },
      { ...point, seriesId: 'forecast-line', seriesName: 'Profit · forecast' },
    ])
    expect(tooltip).toContain('Profit · forecast: <b>EUR 110.00')
  })

  it('preserves literal source names in the income chart', () => {
    const option = buildDonutChartOption(['A < B'], [20], ['green'], 'GBP')
    expect(option.tooltip.formatter({ name: 'A < B', value: 20, percent: 100 })).toContain('A &lt; B')
    expect(option.series[0]?.stillShowZeroSum).toBe(false)
  })
})
