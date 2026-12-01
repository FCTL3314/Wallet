import { format } from 'echarts/core'
import { fmtCompactMoney, fmtMoney } from './format'

export const DONUT_COLORS = ['#5585c5', '#4aaa80', '#e0b84a', '#d46878', '#4cbecb', '#78a8e0']

export interface TooltipBreakdownRow {
  label: string
  value: number
  currency?: string
  prefix?: string
}

export interface ForecastChartInput {
  labels: string[]
  actual: (number | null)[]
  projected: (number | null)[]
  bandFloor: (number | null)[]
  bandHeight: (number | null)[]
  boundary: string | null
}

const BAND_SERIES_ID = 'forecast-band'

interface TooltipParam {
  dataIndex: number
  axisValue: string
  marker: string
  seriesName: string
  seriesId?: string
  value: number | null
}

export function buildLineChartOption(
  periods: string[],
  values: (number | null)[],
  label: string,
  color: string,
  areaColor: string,
  currencyCode: string | null,
  onHover: (dataIndex: number | null) => void,
  isDark = false,
  breakdownByIndex?: (TooltipBreakdownRow[] | null)[],
  extraSeries: unknown[] = [],
) {
  const textMuted = isDark ? 'rgba(255,255,255,0.68)' : 'rgba(0,0,0,0.60)'
  const lineColor = isDark ? 'rgba(255,255,255,0.12)' : 'rgba(0,0,0,0.12)'
  const splitColor = isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.06)'
  const crossColor = isDark ? 'rgba(255,255,255,0.20)' : 'rgba(0,0,0,0.15)'
  const tooltipBg = isDark ? 'rgba(30,30,34,0.96)' : '#ffffff'
  const tooltipBorder = isDark ? 'rgba(255,255,255,0.12)' : 'rgba(0,0,0,0.08)'
  const tooltipText = isDark ? 'rgba(255,255,255,0.92)' : 'rgba(0,0,0,0.85)'
  const fmt = (v: number) => fmtMoney(Number(v), currencyCode)
  return {
    grid: { left: 16, right: 24, bottom: 8, top: 36, containLabel: true },
    tooltip: {
      trigger: 'axis',
      confine: true,
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      textStyle: { color: tooltipText },
      axisPointer: { type: 'cross', crossStyle: { color: crossColor } },
      formatter: (params: TooltipParam[]) => {
        const p = params.find(
          (entry) => !String(entry.seriesId ?? '').startsWith(BAND_SERIES_ID) && Number.isFinite(entry.value),
        )
        const idx = p?.dataIndex ?? null
        onHover(idx)
        if (!p) return ''
        const val = format.encodeHTML(fmt(Number(p.value)))
        let html = `<span style="font-size:11px;color:${textMuted}">${format.encodeHTML(p.axisValue)}</span><br/>${p.marker}${format.encodeHTML(p.seriesName)}: <b>${val}</b>`
        const rows = idx !== null && breakdownByIndex ? breakdownByIndex[idx] : null
        if (rows && rows.length) {
          html += `<div style="margin-top:6px;padding-top:6px;border-top:1px solid ${lineColor};font-size:11px;">`
          for (const row of rows) {
            const prefix = row.prefix ?? ''
            html += `<div style="display:flex;justify-content:space-between;gap:12px;"><span style="color:${textMuted}">${format.encodeHTML(row.label)}</span><span style="font-variant-numeric:tabular-nums;">${prefix}${format.encodeHTML(fmtMoney(row.value, row.currency ?? currencyCode))}</span></div>`
          }
          html += `</div>`
        }
        return html
      },
    },
    xAxis: {
      type: 'category',
      data: periods,
      boundaryGap: false,
      axisLabel: { color: textMuted, fontSize: 11 },
      axisLine: { lineStyle: { color: lineColor } },
      axisTick: { lineStyle: { color: lineColor } },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      axisLabel: {
        color: textMuted,
        fontSize: 11,
        formatter: (value: number) => fmtCompactMoney(value, currencyCode),
      },
      splitLine: { lineStyle: { color: splitColor } },
    },
    series: [
      {
        name: label,
        type: 'line',
        smooth: 0.4,
        data: values,
        areaStyle: {
          color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [
            { offset: 0, color: areaColor }, { offset: 1, color: 'transparent' },
          ] },
          opacity: 1,
        },
        lineStyle: { color, width: 2 },
        itemStyle: { color },
        symbol: 'circle',
        symbolSize: 5,
        emphasis: { focus: 'series' },
      },
      ...extraSeries,
    ],
  }
}

export function buildForecastSeries(
  input: ForecastChartInput,
  label: string,
  color: string,
  bandColor: string,
  isDark = false,
) {
  const hidden = {
    type: 'line',
    stack: BAND_SERIES_ID,
    stackStrategy: 'all',
    symbol: 'none',
    silent: true,
    lineStyle: { opacity: 0 },
    tooltip: { show: false },
    z: 1,
  }
  return [
    {
      ...hidden,
      id: `${BAND_SERIES_ID}-floor`,
      name: `${label} lower bound`,
      data: input.bandFloor,
      areaStyle: { opacity: 0 },
    },
    {
      ...hidden,
      id: `${BAND_SERIES_ID}-range`,
      name: `${label} range`,
      data: input.bandHeight,
      areaStyle: { color: bandColor, opacity: 1 },
    },
    {
      id: 'forecast-line',
      name: `${label} · forecast`,
      type: 'line',
      smooth: 0.4,
      data: input.projected,
      lineStyle: { color, width: 2, type: 'dashed' },
      itemStyle: { color },
      symbol: 'circle',
      symbolSize: 5,
      z: 3,
      markLine: {
        silent: true,
        symbol: 'none',
        label: { show: false },
        lineStyle: {
          color: isDark ? 'rgba(255,255,255,0.22)' : 'rgba(0,0,0,0.18)',
          type: 'dashed',
          width: 1,
        },
        data: input.boundary === null ? [] : [{ xAxis: input.boundary }],
      },
    },
  ]
}

export function buildDonutChartOption(
  labels: string[],
  values: number[],
  colors: string[],
  currencyCode: string | null,
  isDark = false,
) {
  const tooltipBg = isDark ? 'rgba(30,30,34,0.96)' : '#ffffff'
  const tooltipBorder = isDark ? 'rgba(255,255,255,0.12)' : 'rgba(0,0,0,0.08)'
  const tooltipText = isDark ? 'rgba(255,255,255,0.92)' : 'rgba(0,0,0,0.85)'
  return {
    tooltip: {
      trigger: 'item',
      confine: true,
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      textStyle: { color: tooltipText },
      formatter: (params: { name: string; value: number; percent: number }) =>
        `${format.encodeHTML(params.name)}: <b>${format.encodeHTML(fmtMoney(Number(params.value), currencyCode))}</b> (${params.percent}%)`,
    },
    legend: { show: false },
    series: [
      {
        type: 'pie',
        stillShowZeroSum: false,
        radius: ['44%', '70%'],
        center: ['50%', '50%'],
        data: labels.map((name, i) => ({
          name,
          value: values[i],
          itemStyle: { color: colors[i] },
        })),
        label: { show: false },
        emphasis: {
          label: { show: true, fontSize: 13, fontWeight: 'bold' },
          itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0,0,0,0.15)' },
        },
      },
    ],
  }
}
