<script setup lang="ts">
import {computed, onMounted, ref, watch} from 'vue'
import {RouterLink, useRouter} from 'vue-router'
import {useThemeStore} from '../stores/theme'
import {useAuthStore} from '../stores/auth'
import {
  analyticsApi,
  type GroupBy,
} from '../api/analytics'
import {useReferencesStore} from '../stores/references'
import {storeToRefs} from 'pinia'
import {fmtAmount, fmtDate, fmtMoney, fmtPeriod, fmtRate, fmtSignedMoney, localDateStr} from '../utils/format'
import {buildDonutChartOption, buildForecastSeries, buildLineChartOption, DONUT_COLORS} from '../utils/charts'
import {useAsync} from '../composables/useAsync'
import {useDateRange} from '../composables/useDateRange'
import {useNarrowViewport} from '../composables/useNarrowViewport'
import {useConversionTarget} from '../composables/useConversionTarget'
import {summaryMetrics} from '../features/analytics/model/periodMetrics'
import {heroDigits, heroGrowth, heroTotal} from '../features/analytics/model/hero'
import {historicalQuoteDate, ratesAsOf, unpricedCurrencies} from '../features/analytics/model/rateCoverage'
import {
  buildForecastChartInput,
  clampHorizon,
  forecastPoints,
  horizonLabel,
  horizonsFor,
  projectedPeriods,
} from '../features/analytics/model/forecast'
import {
  balanceSeries,
  chartablePeriods,
  sourcesByPeriod,
  trendBreakdown,
  trendOption,
  trendSeries,
  TREND_OPTIONS,
  type TrendKey,
} from '../features/analytics/model/trend'
import VChart from 'vue-echarts'
import {use} from 'echarts/core'
import {CanvasRenderer} from 'echarts/renderers'
import {LineChart, PieChart} from 'echarts/charts'
import {GridComponent, LegendComponent, MarkLineComponent, TooltipComponent} from 'echarts/components'
import BaseCard from '../components/BaseCard.vue'
import BaseBottomSheet from '../components/BaseBottomSheet.vue'
import BaseDataTable from '../components/BaseDataTable.vue'
import BaseHint from '../components/BaseHint.vue'
import BaseStatCard from '../components/BaseStatCard.vue'
import FormulaStrip from '../components/FormulaStrip.vue'
import PeriodFilterBar from '../components/PeriodFilterBar.vue'
import RateBadge from '../components/RateBadge.vue'
import GrowthBadge from '../components/GrowthBadge.vue'
import PeriodBreakdown from '../components/PeriodBreakdown.vue'
import {
  PhCaretRight,
  PhSparkle,
  PhWarning,
} from '@phosphor-icons/vue'

use([CanvasRenderer, LineChart, PieChart, GridComponent, TooltipComponent, LegendComponent, MarkLineComponent])

const HINT_AVG_INCOME =
    'Average income per period, across the periods where profit could be measured. Income is the sum of the income transactions you recorded.'
const HINT_AVG_EXPENSE =
    'Derived, not recorded: the average of income minus profit per period. It is what your balances imply you spent — Wallet never sums up expense entries for this number.'
const HINT_AVG_PROFIT =
    'Average profit per period. Profit is how much your total balance grew, measured from balance snapshots. All three averages share one denominator, so they reconcile with each other.'
const HINT_COL_PROFIT =
    'Change in your total balance over the period, taken from balance snapshots — not income minus recorded expenses. Money in an account you started tracking this period counts as opening capital, not profit.'
const HINT_COL_EXPENSE =
    'Income minus profit for the period: the money that came in but did not end up in your balances. It is derived from the two columns to the left, never entered by hand, and never goes below zero.'
const HINT_UNMEASURED =
    'No previously tracked account was measured again in this period. Profit and expense are unavailable, and the period is excluded from the averages.'
const HINT_OPENING =
    'Opening balance of an account tracked for the first time in this period. It is money you already had, so it is not counted as profit.'

const HINT_FORECAST =
    'Projected from the periods above, not recorded. Income and profit are extrapolated with a damped trend, expense stays income minus profit, and the balance is carried forward by the projected profit.'
const HINT_OPEN_PERIOD =
    'This period has not finished yet, so it counts only what is recorded so far. The projected row below covers the whole period.'
const FORECAST_STORAGE_KEY = 'wallet.forecast-horizon'
const FORMULA_DISMISS_KEY = 'wallet.analytics-formula-dismissed'
const showFormula = ref(localStorage.getItem(FORMULA_DISMISS_KEY) !== '1')

function dismissFormula() {
  showFormula.value = false
  localStorage.setItem(FORMULA_DISMISS_KEY, '1')
}

const NARROW_X_LABEL_LIMIT = 5
const TREND_HEIGHT = '260px'
const TREND_HEIGHT_NARROW = '220px'

const refs = useReferencesStore()
const {currencies, storageAccounts, loaded: refsLoaded} = storeToRefs(refs)
const accountCurrencies = computed(() => {
  const usedIds = new Set(storageAccounts.value.map(account => account.currency_id))
  const matching = currencies.value.filter(currency => usedIds.has(currency.id))
  return matching.length ? matching : currencies.value
})
const themeStore = useThemeStore()
const isDark = computed(() => themeStore.mode === 'dark')

interface ReportFilters {
  userId: number
  from: string
  to: string
  preset: string
  group: GroupBy
  currency: number | 'all'
  target: string
}

const router = useRouter()
const auth = useAuthStore()
const saved = router.options.history.state.walletReport as ReportFilters | undefined
const visit = saved && saved.userId === auth.user?.id ? saved : undefined
const groupBy = ref<GroupBy>(visit?.group ?? 'month')
const forecastHorizon = ref(clampHorizon(Number(localStorage.getItem(FORECAST_STORAGE_KEY)) || 0, groupBy.value))

const forecastAvailable = computed(() => {
  const today = localDateStr()
  return dateFrom.value <= today && today <= dateTo.value
})
const selectedCurrencyId = ref<number | 'all'>('all')
const {convertTo: convertToCurrency} = useConversionTarget()

const isAllMode = computed(() => selectedCurrencyId.value === 'all')

const {dateFrom, dateTo, activePreset, allRange, initRange, rangeLoaded} = useDateRange('YTD')
if (visit) {
  dateFrom.value = visit.from
  dateTo.value = visit.to
  activePreset.value = visit.preset
  const restoreCurrency = () => {
    if (visit.currency !== 'all' && refs.currencyById(visit.currency)) selectedCurrencyId.value = visit.currency
    if (refs.currencyByCode(visit.target)) convertToCurrency.value = visit.target
  }
  if (refsLoaded.value) restoreCurrency()
  else watch(refsLoaded, restoreCurrency, { once: true })
}

watch([dateFrom, dateTo, activePreset, groupBy, selectedCurrencyId, convertToCurrency], () => {
  const route = router.currentRoute.value
  if (route.name !== 'Analytics' || !auth.user || !refsLoaded.value) return
  router.options.history.replace(route.fullPath, { walletReport: {
    userId: auth.user.id, from: dateFrom.value, to: dateTo.value, preset: activePreset.value,
    group: groupBy.value, currency: selectedCurrencyId.value, target: convertToCurrency.value,
  } })
})

const hoveredPeriod = ref<string | null>(null)

const {data: report, loading, error, execute: load} = useAsync(async () => {
  const params = {
    date_from: dateFrom.value,
    date_to: dateTo.value,
    group_by: groupBy.value,
    currency_id: isAllMode.value ? undefined : (selectedCurrencyId.value as number),
    convert_to: isAllMode.value && convertToCurrency.value ? convertToCurrency.value : undefined,
    forecast: forecastAvailable.value ? forecastHorizon.value : undefined,
  }
  const [summaryRes, sourceRes] = await Promise.all([
    analyticsApi.summary(params),
    analyticsApi.incomeBySource(params),
  ])
  return {summary: summaryRes.data, sources: sourceRes.data}
}, {keepPreviousData: true})

const periods = computed(() => report.value?.summary.periods ?? [])
const stats = computed(() => report.value?.summary.stats)
const rateCoverage = computed(() => report.value?.summary.rate_coverage ?? null)
const forecast = computed(() => loading.value ? null : report.value?.summary.forecast)
const sourceData = computed(() => report.value?.sources.periods ?? [])
const donutTotals = computed(() => report.value?.sources.totals ?? {})
const donutTotal = computed(() => report.value?.sources.total ?? 0)

const {isNarrow} = useNarrowViewport()
const {isNarrow: reduceMotion} = useNarrowViewport('(prefers-reduced-motion: reduce)')

const reportFilters = computed(() => [refsLoaded.value, dateFrom.value, dateTo.value, groupBy.value, selectedCurrencyId.value, convertToCurrency.value])

watch([reportFilters, forecastHorizon], ([filters], [previousFilters]) => {
  if (filters !== previousFilters) report.value = null
  if (refsLoaded.value) load()
}, {immediate: true})

onMounted(() => {
  initRange()
})

watch(groupBy, (grouping) => {
  forecastHorizon.value = clampHorizon(forecastHorizon.value, grouping)
})

watch(forecastHorizon, (horizon) => {
  localStorage.setItem(FORECAST_STORAGE_KEY, String(horizon))
})

const lastEntry = computed(() => periods.value[periods.value.length - 1] ?? null)
const forecastEntries = computed(() => forecast.value?.periods ?? [])
const projected = computed(() => projectedPeriods(forecastEntries.value))
const chartEntries = computed(() => chartablePeriods(periods.value, projected.value))
const coversOpenPeriod = computed(() =>
    periods.value.some((entry) => projected.value.has(entry.period)),
)

const sourceByPeriod = computed(() => sourcesByPeriod(sourceData.value))
const summaryRows = computed(() => summaryMetrics(periods.value, sourceByPeriod.value).map(row => ({
  ...row,
  closingBalance: heroTotal(row, displayCurrencyCode.value, isAllMode.value),
  partialBalance: row.conversion_missing?.some(code => row.balances[code]),
})))
const lastSummary = computed(() => summaryRows.value[summaryRows.value.length - 1])
const avgIncome = computed(() => lastSummary.value?.avgIncome ?? null)
const avgProfit = computed(() => lastSummary.value?.avgProfit ?? null)
const avgExpense = computed(() => lastSummary.value?.avgExpense ?? null)

const balanceGrowth = computed(() => stats.value?.balance_growth ?? null)
const balanceGrowthConverted = computed(() => stats.value?.balance_growth_converted ?? null)
const isConverted = computed(() => isAllMode.value && hasMultipleCurrencies.value)

const incomeGrowth = computed(() => stats.value?.income_growth ?? null)
const profitGrowth = computed(() => stats.value?.profit_growth ?? null)

const rateAsOf = computed(() => ratesAsOf(rateCoverage.value))

const showRateBadge = computed(() => isConverted.value && !!Object.keys(rateCoverage.value?.currencies ?? {}).length)

const missingCurrencies = computed(() =>
    isConverted.value ? unpricedCurrencies(rateCoverage.value) : [],
)

const missingPeriodRates = computed(() => [...new Set(periods.value.flatMap(entry => entry.conversion_missing ?? []))])
const missingRateLinks = computed(() => [...new Set([...missingPeriodRates.value, ...missingCurrencies.value])].flatMap(code => {
  const currency = refs.currencyByCode(code)
  if (!currency) return []
  const firstMissing = periods.value.find(row => row.conversion_missing?.includes(code))
  const quoteDate = firstMissing && historicalQuoteDate(firstMissing.period, groupBy.value)
  return [{ code, to: { path: '/references', query: { openRates: currency.id, to: convertToCurrency.value, quoteDate } } }]
}))

const displayCurrencyCode = computed(() => {
  if (isAllMode.value) return convertToCurrency.value
  return refs.currencyById(selectedCurrencyId.value as number)?.code ?? null
})

const activeFilterLabels = computed(() => {
  const currency = isConverted.value ? `Totals in ${convertToCurrency.value}` : displayCurrencyCode.value || 'All'
  return forecastAvailable.value && forecastHorizon.value
    ? [currency, `Forecast ${horizonLabel(forecastHorizon.value, groupBy.value)}`]
    : [currency]
})

const displayedBalances = computed(() => lastEntry.value?.balances ?? {})
const hasMultipleCurrencies = computed(() => currencies.value.length > 1)
const showBalanceSplit = computed(() => Object.keys(displayedBalances.value).length > 1)

const heroTotalRaw = computed(() => lastSummary.value?.closingBalance ?? null)

const heroMissingRates = computed<string[]>(() => lastEntry.value?.conversion_missing ?? [])

const heroParts = computed(() => heroTotalRaw.value === null ? null : heroDigits(heroTotalRaw.value))
const heroCcy = computed(() => displayCurrencyCode.value || '')

const heroGrowthStat = computed(() =>
    heroGrowth(
        isAllMode.value,
        balanceGrowthConverted.value,
        balanceGrowth.value,
        heroCcy.value,
    ),
)

const hasPeriodData = computed(() => periods.value.some(entry =>
    Object.keys(entry.balances).length > 0 || entry.income !== 0 || entry.conversion_missing?.length,
))
const isEmptyReport = computed(() =>
    !!report.value && rangeLoaded.value && !allRange.value && !hasPeriodData.value,
)
const averageInterval = computed(() => ({month: 'monthly', quarter: 'quarterly', year: 'yearly'})[groupBy.value])

function showAllActivity() {
  if (!allRange.value) return
  dateFrom.value = allRange.value.from
  dateTo.value = allRange.value.to
  selectedCurrencyId.value = 'all'
  activePreset.value = 'All'
}

const selectedTrend = ref<TrendKey>('balance')
const activeTrend = computed(() => trendOption(selectedTrend.value))

const breakdownRows = computed(() =>
    trendBreakdown(chartEntries.value, selectedTrend.value, sourceByPeriod.value),
)

const trendLabels = computed(() =>
    chartEntries.value.map((e) => fmtPeriod(e.period, groupBy.value)),
)

function highlightPeriod(idx: number | null) {
  hoveredPeriod.value = idx !== null ? (chartEntries.value[idx]?.period ?? null) : null
}

const forecastLabels = computed(() =>
    forecastEntries.value.map((entry) => fmtPeriod(entry.period, groupBy.value)),
)

const actualSeries = computed(() => {
  const key = selectedTrend.value
  if (key === 'balance') {
    return balanceSeries(chartEntries.value, displayCurrencyCode.value, isAllMode.value)
  }
  return trendSeries(chartEntries.value, key, sourceByPeriod.value)
})

const hasTrendValues = computed(() => actualSeries.value.some(value => value !== null) || forecastEntries.value.length > 0)

const chartInput = computed(() =>
    buildForecastChartInput(
        trendLabels.value,
        actualSeries.value,
        forecastLabels.value,
        forecastPoints(forecastEntries.value, selectedTrend.value),
    ),
)

const forecastSeries = computed(() => {
  if (!forecastEntries.value.length) return []
  const style = activeTrend.value
  return buildForecastSeries(
      chartInput.value,
      style.label,
      style.forecastColor,
      style.forecastBand,
      isDark.value,
  )
})

const forecastNote = computed(() => {
  if (loading.value || !forecastHorizon.value || !forecastAvailable.value) return ''
  const data = forecast.value
  if (!data) {
    return 'A forecast needs at least three completed periods with repeat balance measurements.'
  }
  const method = data.method === 'trend'
      ? 'a damped trend'
      : 'a flat level, since there is not yet enough history for a trend'
  const open = coversOpenPeriod.value
      ? ' The period still running is projected too — what it has recorded so far is not final.'
      : ''
  const {income, profit} = data.history_points
  const basis = selectedTrend.value === 'income' ? `${income} income periods`
      : selectedTrend.value === 'expense' ? `${income} income periods and ${profit} measured profit periods`
      : `${profit} measured profit periods`
  return `The dashed line projects ${method} from ${basis}. The shaded band shows the estimated range.${open}`
})

const baseLineOption = computed(() => {
  const key = selectedTrend.value
  const style = activeTrend.value

  return buildLineChartOption(
      chartInput.value.labels,
      chartInput.value.actual,
      style.label,
      style.borderColor,
      style.backgroundColor,
      displayCurrencyCode.value,
      highlightPeriod,
      isDark.value,
      key === 'balance' ? undefined : breakdownRows.value,
      forecastSeries.value,
  )
})

const trendChartHeight = computed(() => (isNarrow.value ? TREND_HEIGHT_NARROW : TREND_HEIGHT))

const xLabelInterval = computed(() => {
  const count = chartInput.value.labels.length
  if (count <= NARROW_X_LABEL_LIMIT) return 0
  return Math.ceil(count / NARROW_X_LABEL_LIMIT) - 1
})

const lineOption = computed(() => {
  const base = {...baseLineOption.value, animation: !reduceMotion.value}
  if (!isNarrow.value) return base
  return {
    ...base,
    grid: {...base.grid, left: 2, right: 10, bottom: 2, top: 28},
    tooltip: {
      ...base.tooltip,
      triggerOn: 'mousemove|click',
      axisPointer: {...base.tooltip.axisPointer, type: 'line'},
    },
    xAxis: {
      ...base.xAxis,
      axisLabel: {
        ...base.xAxis.axisLabel,
        fontSize: 10,
        rotate: 40,
        interval: xLabelInterval.value,
        hideOverlap: true,
        margin: 10,
      },
    },
    yAxis: {
      ...base.yAxis,
      axisLabel: {...base.yAxis.axisLabel, fontSize: 10},
    },
  }
})

const donutStats = computed(() => ({
  entries: Object.entries(donutTotals.value)
      .map(([name, amount], i) => ({name, amount, color: DONUT_COLORS[i % DONUT_COLORS.length]!}))
      .sort((a, b) => b.amount - a.amount),
  total: donutTotal.value,
}))

const donutOption = computed(() => {
  const entries = donutStats.value.entries
  const option = buildDonutChartOption(
      entries.map(item => item.name),
      entries.map(item => item.amount),
      entries.map(item => item.color),
      displayCurrencyCode.value,
      isDark.value,
  )
  return {...option, animation: !reduceMotion.value}
})

const showRateDetails = ref(false)

const detailPeriod = ref<string | null>(null)
const detailRow = computed(() => summaryRows.value.find(row => row.period === detailPeriod.value))
const detailsOpen = computed({
  get: () => detailPeriod.value !== null,
  set: (open: boolean) => { if (!open) detailPeriod.value = null },
})
const summaryMetric = ref<TrendKey | 'avgIncome' | 'avgProfit'>('balance')

const breakdownParams = computed(() => ({
  group_by: groupBy.value,
  currency_id: isAllMode.value ? undefined : (selectedCurrencyId.value as number),
  convert_to: isAllMode.value && convertToCurrency.value ? convertToCurrency.value : undefined,
}))

watch([dateFrom, dateTo, groupBy, selectedCurrencyId, convertToCurrency], () => {
  detailPeriod.value = null
})
</script>

<template>
  <div class="sections">
    <BaseCard v-if="isEmptyReport" title="No activity to report">
      <p class="muted">Record income or a balance to start your report.</p>
      <RouterLink to="/" class="btn btn--sm">Go to dashboard</RouterLink>
    </BaseCard>
    <BaseCard v-else class="filter-card">
      <PeriodFilterBar
          v-model:dateFrom="dateFrom"
          v-model:dateTo="dateTo"
          v-model:groupBy="groupBy"
          v-model:activePreset="activePreset"
          :allRange="allRange"
          :extra-filters="activeFilterLabels"
      >
        <template v-if="hasMultipleCurrencies || accountCurrencies.length > 1" #middle>
          <div class="report-currencies">
            <label v-if="accountCurrencies.length > 1" class="currency-filter">
              <span class="label">Accounts in</span>
              <select v-model="selectedCurrencyId" class="form-input-sm">
                <option value="all">All currencies</option>
                <option v-for="cur in accountCurrencies" :key="cur.id" :value="cur.id">{{ cur.code }}</option>
              </select>
            </label>
            <label v-if="hasMultipleCurrencies && isAllMode" class="currency-filter">
              <span class="label">Show totals in</span>
              <select v-model="convertToCurrency" class="form-input-sm">
                <option v-for="cur in currencies" :key="cur.code" :value="cur.code">{{ cur.code }}</option>
              </select>
            </label>
          </div>
        </template>
      </PeriodFilterBar>
      <p v-if="activePreset === 'custom'" class="muted filter-note">
        Report figures include each full calendar {{ groupBy }} that overlaps this range.
      </p>
    </BaseCard>

    <FormulaStrip v-if="showFormula && hasPeriodData" dismissible @dismiss="dismissFormula" />

    <BaseCard v-if="missingPeriodRates.length || missingCurrencies.length" class="warning-card">
      <div class="row warning-row">
        <PhWarning :size="18" weight="fill" class="warning-icon"/>
        <span v-if="missingPeriodRates.length">
          Historical rates are missing for <strong>{{ missingPeriodRates.join(', ') }}</strong>. Converted figures in the marked periods, averages and forecasts may be incomplete.
        </span>
        <span v-else>
          Rates missing or stale for <strong>{{ missingCurrencies.join(', ') }}</strong> — converted totals may be inaccurate.
        </span>
        <div class="rate-links">
          <RouterLink v-for="link in missingRateLinks" :key="link.code" :to="link.to" class="warning-link">Set {{ link.code }} → {{ convertToCurrency }} rate</RouterLink>
        </div>
      </div>
    </BaseCard>

    <BaseCard v-if="error || refs.error" role="alert">
      <div class="row-between">
        <span>{{ error || refs.error }}</span>
        <button class="btn btn--sm" @click="refs.error ? refs.fetchAll() : load()">Retry</button>
      </div>
    </BaseCard>

    <BaseCard v-if="report && !hasPeriodData && allRange" class="getting-started">
      <h2 class="gs-title">No activity for these filters</h2>
      <p class="gs-lead">Your recorded activity runs from {{ fmtDate(allRange.from) }} to {{ fmtDate(allRange.to) }}.</p>
      <button v-if="activePreset !== 'All' || !isAllMode" class="btn" type="button" @click="showAllActivity">Show all activity</button>
    </BaseCard>

    <div v-if="hasPeriodData" class="card hero">
      <div class="hero-main">
        <div class="hero-label">
          <span class="label">{{ lastSummary?.partialBalance ? 'Partial closing balance' : 'Closing balance' }} · {{ lastEntry && fmtPeriod(lastEntry.period, groupBy) }}</span>
          <GrowthBadge v-if="heroParts && heroGrowthStat && !missingPeriodRates.length" :delta="heroGrowthStat.delta">
            <span v-if="heroGrowthStat.pct !== null">
              {{ heroGrowthStat.pct >= 0 ? '+' : '' }}{{ heroGrowthStat.pct.toFixed(1) }}%
            </span>
            <span v-else>
              {{ fmtSignedMoney(heroGrowthStat.delta, heroCcy) }}
            </span>
            <span class="growth-context">over this range</span>
          </GrowthBadge>
          <RateBadge v-if="showRateBadge" :as-of="rateAsOf" :stale="!!missingCurrencies.length" @click="showRateDetails = true"/>
        </div>
        <div class="hero-number">
          <span class="ccy">{{ heroCcy }}</span>
          <span v-if="heroParts" class="hero-digits">{{ heroParts.sign }}{{ heroParts.whole }}<span class="cents">.{{ heroParts.cents }}</span></span>
          <span v-else class="muted" aria-label="Balance unavailable">—</span>
        </div>
        <div v-if="showBalanceSplit" class="hero-foot">
          <span
              v-for="(val, cur) in displayedBalances"
              :key="cur"
              class="num"
          >{{ fmtMoney(val, String(cur)) }}</span>
        </div>
        <p v-if="heroMissingRates.length" class="muted hero-incomplete">
          Missing exchange rates for {{ heroMissingRates.join(', ') }}. Converted figures for this period may be incomplete.
        </p>
        <div class="hero-actions row">
          <button v-if="lastEntry" type="button" class="btn btn--ghost" aria-haspopup="dialog" @click="detailPeriod = lastEntry.period">
            Balance details <PhCaretRight :size="13" weight="bold" aria-hidden="true"/>
          </button>
        </div>
      </div>
      <div class="hero-side">
        <BaseStatCard flat variant="income" :label="`Average ${averageInterval} income`" :hint="HINT_AVG_INCOME">
          <div class="stat-value">
            <template v-if="avgIncome !== null">
              <span class="stat-currency">{{ heroCcy }}</span>{{ fmtAmount(avgIncome) }}
            </template>
            <span v-else class="muted">—</span>
          </div>
          <div v-if="incomeGrowth && avgIncome !== null && !missingPeriodRates.length" class="stat-foot">
            <GrowthBadge :delta="incomeGrowth.delta">
              <span v-if="incomeGrowth.pct !== null">{{ incomeGrowth.pct.toFixed(1) }}%</span>
              <span v-else>{{ fmtSignedMoney(incomeGrowth.delta, heroCcy) }}</span>
            </GrowthBadge>
            <span>Income · {{ fmtPeriod(incomeGrowth.from_period, groupBy) }} → {{ fmtPeriod(incomeGrowth.to_period, groupBy) }}</span>
          </div>
        </BaseStatCard>
        <hr class="divider"/>
        <BaseStatCard flat variant="expense" :label="`Estimated ${averageInterval} spending · average`" :hint="HINT_AVG_EXPENSE">
          <div class="stat-value">
            <template v-if="avgExpense !== null">
              <span class="stat-currency">{{ heroCcy }}</span>{{ fmtAmount(avgExpense) }}
            </template>
            <span v-else class="muted">—</span>
          </div>
        </BaseStatCard>
        <hr class="divider"/>
        <BaseStatCard flat :variant="avgProfit ? (avgProfit < 0 ? 'expense' : 'income') : undefined" :label="`Average ${averageInterval} net change`" :hint="HINT_AVG_PROFIT">
          <div class="stat-value">
            <template v-if="avgProfit !== null">
              <span class="stat-currency">{{ heroCcy }}</span>{{ fmtAmount(avgProfit) }}
            </template>
            <span v-else class="muted">—</span>
          </div>
          <div v-if="profitGrowth && avgProfit !== null && !missingPeriodRates.length" class="stat-foot">
            <GrowthBadge :delta="profitGrowth.delta">
              <span v-if="profitGrowth.pct !== null">{{ profitGrowth.pct.toFixed(1) }}%</span>
              <span v-else>{{ fmtSignedMoney(profitGrowth.delta, heroCcy) }}</span>
            </GrowthBadge>
            <span>Net change · {{ fmtPeriod(profitGrowth.from_period, groupBy) }} → {{ fmtPeriod(profitGrowth.to_period, groupBy) }}</span>
          </div>
        </BaseStatCard>
        <p v-if="stats?.accountable_period_count === 0" class="muted filter-note">
          No repeat balance measurements in this range. Averages need a balance recorded for the same account in two different periods.
        </p>
      </div>
    </div>

    <BaseCard v-if="hasPeriodData" class="card--flush trend-card">
      <div class="trend-head">
        <div>
          <div class="label">Trend</div>
          <div id="trend-title" class="trend-title">
            {{ activeTrend.label }}
            <span v-if="displayCurrencyCode" class="muted">in {{ displayCurrencyCode }}</span>
          </div>
        </div>
        <div class="trend-controls">
          <div class="segmented" role="group" aria-label="Trend metric">
            <button
                v-for="t in TREND_OPTIONS"
                :key="t.key"
                :aria-pressed="selectedTrend === t.key"
                :class="{ on: selectedTrend === t.key }"
                @click="selectedTrend = t.key"
            >{{ t.label }}
            </button>
          </div>
          <label v-if="forecastAvailable" class="forecast-picker">
            <PhSparkle :size="14" weight="duotone" class="forecast-icon" aria-hidden="true" />
            <span class="label">Forecast</span>
            <select v-model.number="forecastHorizon" class="form-input-sm" aria-label="Forecast horizon">
              <option :value="0">Off</option>
              <option v-for="horizon in horizonsFor(groupBy)" :key="horizon" :value="horizon">
                {{ horizonLabel(horizon, groupBy) }}
              </option>
            </select>
          </label>
        </div>
      </div>
      <v-chart v-if="hasTrendValues" role="img" aria-labelledby="trend-title" :update-options="{ replaceMerge: ['series'] }" :option="lineOption" :style="{ height: trendChartHeight }" autoresize @globalout="hoveredPeriod = null"/>
      <p v-else class="trend-empty muted">No measurements for this trend in the selected periods.</p>
      <p v-if="forecastNote" class="forecast-note muted">{{ forecastNote }}</p>
    </BaseCard>

    <BaseCard v-if="donutTotal > 0"
              :title="displayCurrencyCode ? `Income by source in ${displayCurrencyCode}` : 'Income by source'">
      <div class="donut-wrap">
        <v-chart :option="donutOption" class="donut-chart" aria-hidden="true" autoresize/>
        <div class="donut-legend">
          <div v-for="item in donutStats.entries" :key="item.name" class="donut-row">
            <span class="row donut-row-name">
              <span class="dot" :style="{ background: item.color }"/>
              <span>{{ item.name }}</span>
            </span>
            <span class="num donut-amount">{{ fmtMoney(item.amount, displayCurrencyCode) }}</span>
            <span class="num muted donut-share">
              {{ donutStats.total > 0 ? Math.round(item.amount / donutStats.total * 100) : 0 }}%
            </span>
          </div>
          <div v-if="donutStats.entries.length" class="donut-total row-between">
            <span class="label">Total</span>
            <span class="num">{{ isConverted ? '≈' : '' }}{{ fmtMoney(donutStats.total, displayCurrencyCode) }}</span>
          </div>
        </div>
      </div>
    </BaseCard>

    <BaseDataTable
      v-if="!isEmptyReport && (hasPeriodData || !report || !allRange) && !error && !refs.error"
      class="summary-table"
      :title="`Summary by ${groupBy} · full calendar periods`"
      :loading="loading || !refsLoaded"
      :empty="!hasPeriodData"
      empty-message="No data for the selected period. Try a wider date range."
    >
      <template #actions>
        <span v-if="!isNarrow && hasPeriodData" class="muted table-guide-hint">Select any row to see accounts, income and formula</span>
        <label v-if="isNarrow && hasPeriodData" class="summary-select">
          <span class="label">Show</span>
          <select v-model="summaryMetric" class="form-input-sm" aria-label="Summary metric">
            <option v-for="metric in TREND_OPTIONS" :key="metric.key" :value="metric.key">{{ metric.label }}</option>
            <option value="avgIncome">Running avg income</option>
            <option value="avgProfit">Running avg net change</option>
          </select>
        </label>
      </template>
      <template #head>
        <tr>
          <th>Period details</th>
          <th v-if="!isNarrow || summaryMetric === 'balance'" class="col-num">Balance</th>
          <th v-if="!isNarrow || summaryMetric === 'income'" class="col-num">Income</th>
          <th v-if="!isNarrow || summaryMetric === 'profit'" class="col-num">
            <span class="th-hint">
              Net change
              <BaseHint :text="HINT_COL_PROFIT" label="About net change" :size="12" />
            </span>
          </th>
          <th v-if="!isNarrow || summaryMetric === 'expense'" class="col-num">
            <span class="th-hint">
              Estimated spending
              <BaseHint :text="HINT_COL_EXPENSE" label="About estimated spending" :size="12" />
            </span>
          </th>
          <th v-if="!isNarrow || summaryMetric === 'avgIncome'" class="col-num">Running avg income</th>
          <th v-if="!isNarrow || summaryMetric === 'avgProfit'" class="col-num">Running avg net change</th>
        </tr>
      </template>
      <template #body>
        <tr
          v-for="row in summaryRows"
          :key="row.period"
          class="row-expandable"
          :class="{ 'row-highlighted': row.period === hoveredPeriod }"
          @click="detailPeriod = row.period"
        >
          <td>
            <button
              type="button"
              class="row-toggle"
              aria-haspopup="dialog"
              :aria-label="`Show how ${fmtPeriod(row.period, groupBy)} was calculated`"
              @click.stop="detailPeriod = row.period"
            >
              <PhCaretRight
                :size="14"
                weight="bold"
                aria-hidden="true"
              />
              {{ fmtPeriod(row.period, groupBy) }}
            </button>
            <BaseHint
              v-if="row.is_bootstrap"
              text="Starting balance snapshot — reflects initial capital, not earned income."
              label="About Initial period"
            >
              <span class="badge-initial">Initial</span>
            </BaseHint>
            <BaseHint
              v-else-if="Object.keys(row.opening_capital ?? {}).length"
              :text="HINT_OPENING"
              label="About Opening balance"
            >
              <span class="badge-initial">Opening</span>
            </BaseHint>
            <BaseHint
              v-if="!row.is_measured && !row.is_bootstrap"
              :text="HINT_UNMEASURED"
              label="About Unmeasured period"
            >
              <span class="badge-unmeasured">Unmeasured</span>
            </BaseHint>
            <span v-if="row.conversion_missing?.length" class="chip chip--warn">
              Missing rate · {{ row.conversion_missing.join(', ') }}
            </span>
            <BaseHint
              v-if="projected.has(row.period)"
              :text="HINT_OPEN_PERIOD"
              label="About open period"
            >
              <span class="badge-open">So far</span>
            </BaseHint>
          </td>
          <td v-if="!isNarrow || summaryMetric === 'balance'" class="col-num">
            <span v-if="row.closingBalance !== null" class="num">{{ fmtMoney(row.closingBalance, displayCurrencyCode) }}</span>
            <span v-else class="muted">—</span>
          </td>
          <td v-if="!isNarrow || summaryMetric === 'income'" class="col-num" :class="row.metrics.income === null ? 'muted' : 'up'">
            {{ row.metrics.income === null ? '—' : fmtMoney(row.metrics.income, displayCurrencyCode) }}
          </td>
          <td v-if="!isNarrow || summaryMetric === 'profit'" class="col-num" :class="row.metrics.profit === null ? 'muted' : row.metrics.profit >= 0 ? 'up' : 'down'">
            {{ row.metrics.profit === null ? '—' : fmtMoney(row.metrics.profit, displayCurrencyCode) }}
          </td>
          <td v-if="!isNarrow || summaryMetric === 'expense'" class="col-num" :class="row.metrics.expense !== null && row.metrics.expense > 0 ? 'down' : 'muted'">
            {{ row.metrics.expense === null ? '—' : fmtMoney(row.metrics.expense, displayCurrencyCode) }}
          </td>
          <td v-if="!isNarrow || summaryMetric === 'avgIncome'" class="col-num">{{ row.avgIncome === null ? '—' : fmtMoney(row.avgIncome, displayCurrencyCode) }}</td>
          <td v-if="!isNarrow || summaryMetric === 'avgProfit'" class="col-num">{{ row.avgProfit === null ? '—' : fmtMoney(row.avgProfit, displayCurrencyCode) }}</td>
        </tr>
        <tr
            v-for="row in forecastEntries"
            :key="`forecast-${row.period}`"
            class="row-forecast"
        >
          <td>
            {{ fmtPeriod(row.period, groupBy) }}
            <BaseHint :text="HINT_FORECAST" label="About forecast row">
              <span class="badge-forecast">Forecast</span>
            </BaseHint>
          </td>
          <td v-if="!isNarrow || summaryMetric === 'balance'" class="col-num">{{ fmtMoney(row.balance.value, displayCurrencyCode) }}</td>
          <td v-if="!isNarrow || summaryMetric === 'income'" class="col-num">{{ fmtMoney(row.income.value, displayCurrencyCode) }}</td>
          <td v-if="!isNarrow || summaryMetric === 'profit'" class="col-num">{{ fmtMoney(row.profit.value, displayCurrencyCode) }}</td>
          <td v-if="!isNarrow || summaryMetric === 'expense'" class="col-num">{{ fmtMoney(row.derived_expense.value, displayCurrencyCode) }}</td>
          <td v-if="!isNarrow || summaryMetric === 'avgIncome'" class="col-num muted">—</td>
          <td v-if="!isNarrow || summaryMetric === 'avgProfit'" class="col-num muted">—</td>
        </tr>
      </template>
    </BaseDataTable>

    <BaseBottomSheet v-model="detailsOpen" :title="detailPeriod ? `Period details · ${fmtPeriod(detailPeriod, groupBy)}` : 'Period details'" :show-done="false">
      <div v-if="detailRow && detailRow.closingBalance !== null" class="detail-total">
        <span>{{ detailRow.partialBalance ? 'Partial closing balance' : 'Closing balance' }}</span>
        <strong class="num">{{ fmtMoney(detailRow.closingBalance, displayCurrencyCode) }}</strong>
      </div>
      <PeriodBreakdown v-if="detailPeriod" :params="{ period: detailPeriod, ...breakdownParams }" />
    </BaseBottomSheet>

    <BaseBottomSheet v-model="showRateDetails" title="Latest exchange rates" :show-done="false">
      <template v-if="rateCoverage">
      <div class="stack rate-grid">
        <div v-for="(entry, code) in rateCoverage.currencies" :key="code" class="row rate-row">
          <span class="num rate-pair">1 {{ code }}</span>
          <span class="muted rate-eq">=</span>
          <span class="num rate-rate" :class="{ 'down': !entry.rate }">
            {{ entry.rate ? fmtRate(Number(entry.rate)) : '—' }} {{ rateCoverage.base_currency }}
          </span>
          <span class="chip" :class="{
            'chip--income': entry.status === 'ok',
            'chip--warn': entry.status === 'stale',
            'chip--expense': entry.status === 'missing'
          }">{{ entry.status === 'ok' ? 'Current' : entry.status === 'stale' ? 'Outdated' : 'Missing' }}</span>
          <span v-if="entry.valid_date" class="muted">{{ fmtDate(entry.valid_date) }}</span>
          <RouterLink
              v-if="code !== rateCoverage.base_currency && refs.currencyByCode(String(code))"
              :to="{ path: '/references', query: { openRates: refs.currencyByCode(String(code))!.id, to: rateCoverage.base_currency } }"
              class="btn btn--sm btn--ghost rate-set-btn"
          >Set rate
          </RouterLink>
        </div>
      </div>
      </template>
    </BaseBottomSheet>
  </div>
</template>

<style scoped>
.filter-note { margin: 8px 0 0; font-size: 13px; }

.trend-empty { padding: 32px 22px; text-align: center; }

.filter-card {
  padding: 14px 16px;
}

.getting-started { display: grid; justify-items: start; gap: 12px; }
.gs-title { font-family: var(--font-display); font-size: 24px; letter-spacing: -0.02em; }
.gs-lead { max-width: 62ch; font-size: 14px; line-height: 1.5; color: var(--ink-2); }
.report-currencies, .summary-select { display: inline-flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.currency-filter { display: inline-flex; align-items: center; gap: 6px; }
.forecast-picker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 6px 4px 10px;
  border-radius: var(--r-pill);
  background: var(--glass-control);
  border: 1px solid var(--glass-edge);
}
.forecast-picker select {
  border: 0;
  background: transparent;
  padding: 3px 6px;
  font-weight: 600;
  color: var(--accent-ink);
}
.forecast-icon { color: var(--accent-ink); flex-shrink: 0; }
.table-guide-hint { font-size: 12.5px; }
.growth-context { font-weight: 400; }

@media (max-width: 640px) {
  .report-currencies { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); }
  .summary-table :deep(.card-header) { align-items: flex-start; flex-direction: column; }
  .summary-select { width: 100%; }
  .summary-select select { flex: 1; min-width: 0; }
  .summary-table :deep(.data-table) { table-layout: fixed; }
  .summary-table :deep(.data-table th), .summary-table :deep(.data-table td) { white-space: normal; overflow-wrap: anywhere; }
}

.th-hint {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  cursor: help;
}

.th-hint svg {
  color: var(--ink-4);
  flex-shrink: 0;
}

.row-highlighted {
  background: var(--glass-accent);
  transition: background var(--t-fast) var(--ease);
}

.badge-initial {
  display: inline-block;
  margin-left: 8px;
  padding: 2px 8px;
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--accent-ink);
  background: var(--glass-accent);
  border-radius: var(--r-pill);
  vertical-align: middle;
}

.row-expandable {
  cursor: pointer;
}

.row-toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: none;
  background: none;
  padding: 4px 2px;
  cursor: pointer;
  color: var(--accent-ink);
  font-weight: 600;
}

.row-toggle:focus-visible {
  outline: none;
  box-shadow: var(--focus-ring);
  border-radius: var(--r-pill);
}

@media (hover: hover) {
  .row-expandable:hover {
    background: var(--glass-selected);
  }
}

.badge-unmeasured,
.badge-open {
  display: inline-block;
  margin-left: 8px;
  padding: 2px 8px;
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--ink-3);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
  border-radius: var(--r-pill);
  vertical-align: middle;
  cursor: help;
}

.hero-incomplete {
  margin: 10px 0 0;
  font-size: 12px;
  line-height: 1.55;
  max-width: 52ch;
}

.warning-card {
  background: var(--glass-warning);
  border-color: color-mix(in srgb, var(--warning) 40%, var(--glass-edge));
}

.warning-row {
  gap: 10px;
  flex-wrap: wrap;
  font-size: 13px;
}

.warning-icon {
  color: var(--warning-ink);
  flex-shrink: 0;
}

.rate-links {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-left: auto;
}
.warning-link {
  color: var(--accent-ink);
  font-weight: 500;
  text-decoration: none;
}

@media (hover: hover) {
  .warning-link:hover {
    text-decoration: underline;
  }
}

.hero-actions {
  gap: 10px;
  flex-wrap: wrap;
}

.trend-card {
  padding: 18px 22px 8px;
}

.trend-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
  max-width: 100%;
}
.trend-controls .segmented { flex-wrap: wrap; border-radius: var(--r-inner); }
.forecast-note {
  margin: 10px 2px 0;
  font-size: 11px;
  line-height: 1.5;
}
.row-forecast > td {
  color: var(--ink-3);
  background: var(--glass-control);
  font-style: italic;
}
.row-expandable + .row-forecast > td,
.row-forecast:first-child > td {
  border-top: 1px dashed var(--hairline);
}
.badge-forecast {
  display: inline-block;
  margin-left: 8px;
  padding: 2px 8px;
  font-size: 10px;
  font-weight: 500;
  font-style: normal;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--ink-3);
  background: var(--glass-panel);
  border: 1px dashed var(--hairline);
  border-radius: var(--r-pill);
  vertical-align: middle;
  cursor: help;
}
.trend-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.trend-title {
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 600;
  margin-top: 4px;
  letter-spacing: -0.01em;
}

.donut-chart {
  width: 220px;
  height: 220px;
  flex-shrink: 0;
}

.donut-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, auto) 4ch;
  align-items: baseline;
  gap: 12px;
  padding: 5px 0;
  font-size: 13px;
}

.donut-row-name {
  gap: 8px;
  min-width: 0;
  overflow-wrap: anywhere;
}

.donut-row-name .dot {
  flex: none;
}

.donut-amount, .donut-share {
  text-align: right;
  overflow-wrap: anywhere;
}

.donut-total {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--hairline);
  font-weight: 600;
}

.detail-total {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 8px;
  padding: 14px;
  border-radius: var(--r-inner);
  background: var(--glass-accent);
  color: var(--accent-ink);
}
.detail-total strong { font-family: var(--font-display); font-size: 22px; overflow-wrap: anywhere; }

.rate-grid {
  gap: 8px;
}

.rate-row {
  font-size: 13px;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.rate-pair {
  font-weight: 600;
  min-width: 60px;
}

.rate-eq {
  font-size: 12px;
}

.rate-rate {
  font-weight: 600;
  min-width: 110px;
}

.rate-set-btn {
  margin-left: auto;
}
</style>
