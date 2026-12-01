<script setup lang="ts">
import {computed, onMounted, ref, watch} from 'vue'
import {RouterLink} from 'vue-router'
import {useThemeStore} from '../stores/theme'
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
import {ratesAsOf, unpricedCurrencies} from '../features/analytics/model/rateCoverage'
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
import BaseDataTable from '../components/BaseDataTable.vue'
import BaseStatCard from '../components/BaseStatCard.vue'
import PeriodFilterBar from '../components/PeriodFilterBar.vue'
import RateBadge from '../components/RateBadge.vue'
import GrowthBadge from '../components/GrowthBadge.vue'
import PeriodBreakdown from '../components/PeriodBreakdown.vue'
import {
  PhArrowsClockwise,
  PhCaretDown,
  PhCaretRight,
  PhCheck,
  PhInfo,
  PhWallet,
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

const NARROW_X_LABEL_LIMIT = 5
const TREND_HEIGHT = '260px'
const TREND_HEIGHT_NARROW = '220px'

const refs = useReferencesStore()
const {currencies, loaded: refsLoaded} = storeToRefs(refs)
const themeStore = useThemeStore()
const isDark = computed(() => themeStore.mode === 'dark')

const groupBy = ref<GroupBy>('month')
const forecastHorizon = ref(clampHorizon(Number(localStorage.getItem(FORECAST_STORAGE_KEY)) || 0, 'month'))

const forecastAvailable = computed(() => {
  const today = localDateStr()
  return dateFrom.value <= today && today <= dateTo.value
})
const selectedCurrencyId = ref<number | 'all'>('all')
const {convertTo: convertToCurrency} = useConversionTarget()

const isAllMode = computed(() => selectedCurrencyId.value === 'all')

const {dateFrom, dateTo, activePreset, allRange, initRange, rangeLoaded} = useDateRange('YTD')

const {data: latestBalances, execute: loadBreakdown} = useAsync(async () => (await analyticsApi.balanceBreakdown()).data.accounts)
const breakdown = computed(() => latestBalances.value ?? [])
const visibleAccounts = computed(() => breakdown.value.filter(item => isAllMode.value || item.currency === displayCurrencyCode.value))
const showBreakdown = ref(false)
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
  loadBreakdown()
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
const summaryRows = computed(() => summaryMetrics(periods.value, sourceByPeriod.value))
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

const showRateBadge = computed(() => isAllMode.value && hasMultipleCurrencies.value && rateAsOf.value !== null)

const missingCurrencies = computed(() =>
    isConverted.value ? unpricedCurrencies(rateCoverage.value) : [],
)

const missingPeriodRates = computed(() => [...new Set(periods.value.flatMap(entry => entry.conversion_missing ?? []))])

const displayCurrencyCode = computed(() => {
  if (isAllMode.value) return convertToCurrency.value
  return refs.currencyById(selectedCurrencyId.value as number)?.code ?? null
})

const displayedBalances = computed(() => lastEntry.value?.balances ?? {})
const hasMultipleCurrencies = computed(() => currencies.value.length > 1)
const showBalanceSplit = computed(() => Object.keys(displayedBalances.value).length > 1)

const heroTotalRaw = computed(() =>
    heroTotal(lastEntry.value, displayCurrencyCode.value, isAllMode.value),
)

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

interface SetupStep {
  title: string
  description: string
  to: string
  cta: string
  done: boolean
}

const hasIncomeRecorded = computed(() => periods.value.some((e) => e.income > 0))
const hasBalanceRecorded = computed(() => breakdown.value.length > 0)

const isEmptyDashboard = computed(
    () => !!report.value && !!latestBalances.value && rangeLoaded.value && !allRange.value && !hasIncomeRecorded.value && !hasBalanceRecorded.value,
)

const setupSteps = computed<SetupStep[]>(() => [
  {
    title: 'Create a storage account',
    description: 'A storage location (a bank, a wallet, cash) plus the currency you keep there.',
    to: '/references?tab=accounts',
    cta: 'Open references',
    done: refs.storageAccounts.length > 0,
  },
  {
    title: 'Record your income',
    description: 'Every payment you receive, tagged with the source it came from.',
    to: '/transactions?create=1',
    cta: 'Add income',
    done: hasIncomeRecorded.value,
  },
  {
    title: 'Take your first balance snapshot',
    description: 'Record what each account holds. The next snapshot lets Wallet measure how much the balance changed.',
    to: '/balance-snapshots?create=1',
    cta: 'Add snapshot',
    done: hasBalanceRecorded.value,
  },
])

const hasPeriodData = computed(() => periods.value.some(entry =>
    Object.keys(entry.balances).length > 0 || entry.income !== 0 || entry.conversion_missing?.length,
))
const showOverview = computed(() => hasPeriodData.value && !isEmptyDashboard.value)

const selectedTrend = ref<TrendKey>('balance')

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
  const style = trendOption(selectedTrend.value)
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
  const style = trendOption(key)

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

const expandedPeriod = ref<string | null>(null)

function toggleRow(period: string) {
  expandedPeriod.value = expandedPeriod.value === period ? null : period
}

const breakdownParams = computed(() => ({
  group_by: groupBy.value,
  currency_id: isAllMode.value ? undefined : (selectedCurrencyId.value as number),
  convert_to: isAllMode.value && convertToCurrency.value ? convertToCurrency.value : undefined,
}))

watch([dateFrom, dateTo, groupBy, selectedCurrencyId, convertToCurrency], () => {
  expandedPeriod.value = null
})
</script>

<template>
  <div class="sections">
    <BaseCard data-onboarding="dashboard-period-filter" class="filter-card">
      <PeriodFilterBar
          v-model:dateFrom="dateFrom"
          v-model:dateTo="dateTo"
          v-model:groupBy="groupBy"
          v-model:activePreset="activePreset"
          :allRange="allRange"
          :extra-filters="[isConverted ? `All → ${convertToCurrency}` : displayCurrencyCode || 'All']"
      >
        <template #middle>
          <span class="label">Currency</span>
          <div class="segmented" role="group" aria-label="Currency">
            <button :aria-pressed="selectedCurrencyId === 'all'" :class="{ on: selectedCurrencyId === 'all' }" @click="selectedCurrencyId = 'all'">All</button>
            <button
                v-for="cur in currencies"
                :key="cur.id"
                :aria-pressed="selectedCurrencyId === cur.id"
                :class="{ on: selectedCurrencyId === cur.id }"
                @click="selectedCurrencyId = cur.id"
            >{{ cur.code }}
            </button>
          </div>
          <template v-if="isAllMode && currencies.length > 1">
            <span class="muted ccy-arrow">→</span>
            <span class="label">in</span>
            <div class="segmented segmented--mini">
              <button
                  v-for="cur in currencies"
                  :key="cur.code"
                  :aria-pressed="convertToCurrency === cur.code"
                :class="{ on: convertToCurrency === cur.code }"
                  @click="convertToCurrency = cur.code"
              >{{ cur.code }}
              </button>
            </div>
          </template>
        </template>
      </PeriodFilterBar>
      <p v-if="activePreset === 'custom'" class="muted filter-note">
        Dashboard figures include each full calendar {{ groupBy }} that overlaps this range.
      </p>
    </BaseCard>

    <BaseCard v-if="missingPeriodRates.length || missingCurrencies.length" class="warning-card">
      <div class="row warning-row">
        <PhWarning :size="18" weight="fill" class="warning-icon"/>
        <span v-if="missingPeriodRates.length">
          Historical rates are missing for <strong>{{ missingPeriodRates.join(', ') }}</strong>. Converted figures in the marked periods, averages and forecasts may be incomplete.
        </span>
        <span v-else>
          Rates missing or stale for <strong>{{ missingCurrencies.join(', ') }}</strong> — converted totals may be inaccurate.
        </span>
        <RouterLink :to="{ path: '/references', query: { openRates: refs.currencyByCode(missingPeriodRates[0] ?? missingCurrencies[0] ?? '')?.id } }" class="warning-link">Set manual rate</RouterLink>
      </div>
    </BaseCard>

    <BaseCard v-if="error || refs.error" role="alert">
      <div class="row-between">
        <span>{{ error || refs.error }}</span>
        <button class="btn btn--sm" @click="refs.error ? refs.fetchAll() : load()">Retry</button>
      </div>
    </BaseCard>

    <BaseCard v-if="isEmptyDashboard" class="getting-started">
      <div>
        <div class="label">Getting started</div>
        <h2 class="gs-title">Nothing to chart yet</h2>
        <p class="muted gs-lead">
          Start with a storage account. Record income to see where it comes from, and take balance
          snapshots to track what you hold and how it changes.
        </p>
      </div>
      <ol class="gs-steps">
        <li
            v-for="(step, i) in setupSteps"
            :key="step.to"
            class="gs-step"
            :class="{ 'gs-step--done': step.done }"
        >
          <span class="gs-step-num" aria-hidden="true">
            <PhCheck v-if="step.done" :size="13" weight="bold"/>
            <template v-else>{{ i + 1 }}</template>
          </span>
          <div class="gs-step-body">
            <div class="gs-step-title">
              {{ step.title }}
              <span v-if="step.done" class="chip chip--income gs-step-chip">done</span>
            </div>
            <p class="muted gs-step-text">{{ step.description }}</p>
          </div>
          <RouterLink :to="step.to" class="btn btn--sm gs-step-link">{{ step.cta }}</RouterLink>
        </li>
      </ol>
    </BaseCard>

    <div v-if="showOverview" class="card hero">
      <div class="hero-main">
        <div class="hero-label">
          <span class="label">Closing balance</span>
          <GrowthBadge v-if="heroParts && heroGrowthStat" :delta="heroGrowthStat.delta">
            <span v-if="heroGrowthStat.pct !== null">
              {{ heroGrowthStat.pct >= 0 ? '+' : '' }}{{ heroGrowthStat.pct.toFixed(1) }}%
            </span>
            <span v-else>
              {{ fmtSignedMoney(heroGrowthStat.delta, heroCcy) }}
            </span>
          </GrowthBadge>
          <RateBadge v-if="showRateBadge" :as-of="rateAsOf" :stale="!!missingCurrencies.length"/>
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
          <RouterLink to="/transactions?create=1" class="btn btn--primary">+ Add income</RouterLink>
          <RouterLink to="/balance-snapshots?create=1" class="btn">+ New snapshot</RouterLink>
          <button
              v-if="visibleAccounts.length"
              :aria-expanded="showBreakdown"
              class="btn btn--ghost"
              @click="showBreakdown = !showBreakdown"
          >
            <PhCaretRight
                :size="13"
                weight="bold"
                :class="['accounts-caret', { 'accounts-caret--open': showBreakdown }]"
            />
            Latest snapshots
          </button>
        </div>
        <div v-if="showBreakdown && visibleAccounts.length" class="hero-breakdown">
          <div v-for="item in visibleAccounts" :key="item.account_id" class="hero-breakdown-row">
            <PhWallet :size="13" weight="duotone"/>
            <span class="muted hero-breakdown-label">{{ item.account_label }}</span>
            <span class="num hero-breakdown-amt">{{ fmtMoney(item.latest_snapshot_amount, item.currency) }}</span>
            <span class="muted hero-breakdown-date">{{ fmtDate(item.latest_snapshot_date) }}</span>
          </div>
        </div>
      </div>
      <div class="hero-side">
        <BaseStatCard flat variant="income" label="Avg income / period" :hint="HINT_AVG_INCOME">
          <div class="stat-value">
            <template v-if="avgIncome !== null">
              <span class="stat-currency">{{ heroCcy }}</span>{{ fmtAmount(avgIncome) }}
            </template>
            <span v-else class="muted">—</span>
          </div>
          <div v-if="incomeGrowth && avgIncome !== null" class="stat-foot">
            <GrowthBadge :delta="incomeGrowth.delta">
              <span v-if="incomeGrowth.pct !== null">{{ incomeGrowth.pct.toFixed(1) }}%</span>
              <span v-else>{{ fmtSignedMoney(incomeGrowth.delta, heroCcy) }}</span>
            </GrowthBadge>
          </div>
        </BaseStatCard>
        <hr class="divider"/>
        <BaseStatCard flat variant="expense" label="Avg expense / period" :hint="HINT_AVG_EXPENSE">
          <div class="stat-value">
            <template v-if="avgExpense !== null">
              <span class="stat-currency">{{ heroCcy }}</span>{{ fmtAmount(avgExpense) }}
            </template>
            <span v-else class="muted">—</span>
          </div>
        </BaseStatCard>
        <hr class="divider"/>
        <BaseStatCard flat :variant="avgProfit ? (avgProfit < 0 ? 'expense' : 'income') : undefined" label="Avg profit / period" :hint="HINT_AVG_PROFIT">
          <div class="stat-value">
            <template v-if="avgProfit !== null">
              <span class="stat-currency">{{ heroCcy }}</span>{{ fmtAmount(avgProfit) }}
            </template>
            <span v-else class="muted">—</span>
          </div>
          <div v-if="profitGrowth && avgProfit !== null" class="stat-foot">
            <GrowthBadge :delta="profitGrowth.delta">
              <span v-if="profitGrowth.pct !== null">{{ profitGrowth.pct.toFixed(1) }}%</span>
              <span v-else>{{ fmtSignedMoney(profitGrowth.delta, heroCcy) }}</span>
            </GrowthBadge>
          </div>
        </BaseStatCard>
      </div>
    </div>

    <BaseCard v-if="showOverview" class="card--flush trend-card">
      <div class="trend-head">
        <div>
          <div class="label">Trend</div>
          <div class="trend-title">
            {{ TREND_OPTIONS.find(o => o.key === selectedTrend)?.label }}
            <span v-if="isConverted" class="muted">· ≈{{ convertToCurrency }}</span>
          </div>
        </div>
        <div class="trend-controls">
          <div class="segmented">
            <button
                v-for="t in TREND_OPTIONS"
                :key="t.key"
                :aria-pressed="selectedTrend === t.key"
                :class="{ on: selectedTrend === t.key }"
                @click="selectedTrend = t.key"
            >{{ t.label }}
            </button>
          </div>
          <span v-if="forecastAvailable" class="label">Forecast</span>
          <div v-if="forecastAvailable" class="segmented segmented--mini" role="group" aria-label="Forecast horizon">
            <button
                :aria-pressed="forecastHorizon === 0"
                :class="{ on: forecastHorizon === 0 }"
                @click="forecastHorizon = 0"
            >Off
            </button>
            <button
                v-for="horizon in horizonsFor(groupBy)"
                :key="horizon"
                :aria-pressed="forecastHorizon === horizon"
                :class="{ on: forecastHorizon === horizon }"
                @click="forecastHorizon = horizon"
            >{{ horizonLabel(horizon, groupBy) }}
            </button>
          </div>
        </div>
      </div>
      <v-chart v-if="hasTrendValues" :update-options="{ replaceMerge: ['series'] }" :option="lineOption" :style="{ height: trendChartHeight }" autoresize @globalout="hoveredPeriod = null"/>
      <p v-else class="trend-empty muted">No measurements for this trend in the selected periods.</p>
      <p v-if="forecastNote" class="forecast-note muted">{{ forecastNote }}</p>
    </BaseCard>

    <BaseCard v-if="donutTotal > 0"
              :title="isConverted ? `Income by source · ≈${convertToCurrency}` : 'Income by source'">
      <div class="donut-wrap">
        <v-chart :option="donutOption" class="donut-chart" autoresize/>
        <div class="donut-legend">
          <div v-for="item in donutStats.entries" :key="item.name" class="row-between donut-row">
            <span class="row donut-row-name">
              <span class="dot" :style="{ background: item.color }"/>
              <span>{{ item.name }}</span>
            </span>
            <span class="num muted">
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
      v-if="!isEmptyDashboard && !error && !refs.error"
      :title="`Summary by ${groupBy} · full calendar periods`"
      :loading="loading || !refsLoaded"
      :empty="!hasPeriodData"
      empty-message="No data for the selected period. Try a wider date range."
    >
      <template #head>
        <tr>
          <th>Period</th>
          <th class="col-num">Balance</th>
          <th class="col-num">Income</th>
          <th class="col-num">
            <span class="th-hint" :title="HINT_COL_PROFIT">
              Profit<PhInfo :size="12" weight="bold" aria-hidden="true"/>
            </span>
          </th>
          <th class="col-num">
            <span class="th-hint" :title="HINT_COL_EXPENSE">
              Expense<PhInfo :size="12" weight="bold" aria-hidden="true"/>
            </span>
          </th>
          <th class="col-num">Running avg income</th>
          <th class="col-num">Running avg profit</th>
        </tr>
      </template>
      <template #body>
        <template v-for="row in summaryRows" :key="row.period">
        <tr
          class="row-expandable"
          :class="{
            'row-highlighted': row.period === hoveredPeriod,
            'row-open': row.period === expandedPeriod,
          }"
          @click="toggleRow(row.period)"
        >
          <td>
            <button
              type="button"
              class="row-toggle"
              :aria-expanded="row.period === expandedPeriod"
              :aria-label="`Show how ${fmtPeriod(row.period, groupBy)} was calculated`"
              @click.stop="toggleRow(row.period)"
            >
              <PhCaretRight
                :size="11"
                weight="bold"
                aria-hidden="true"
                :class="['row-caret', { 'row-caret--open': row.period === expandedPeriod }]"
              />
            </button>
            {{ fmtPeriod(row.period, groupBy) }}
            <span
              v-if="row.is_bootstrap"
              class="badge-initial"
              title="Starting balance snapshot — reflects initial capital, not earned income."
            >Initial</span>
            <span
              v-else-if="Object.keys(row.opening_capital ?? {}).length"
              class="badge-initial"
              :title="HINT_OPENING"
            >Opening</span>
            <span
              v-if="!row.is_measured && !row.is_bootstrap"
              class="badge-unmeasured"
              :title="HINT_UNMEASURED"
            >Unmeasured</span>
            <span v-if="row.conversion_missing?.length" class="chip chip--warn">
              Missing rate · {{ row.conversion_missing.join(', ') }}
            </span>
            <span
              v-if="projected.has(row.period)"
              class="badge-open"
              :title="HINT_OPEN_PERIOD"
            >So far</span>
          </td>
          <td class="col-num">
            <template v-if="Object.keys(row.balances).length">
              <div class="balance-cell">
                <span v-for="(val, cur) in row.balances" :key="cur" class="num">
                  {{ fmtMoney(val, String(cur)) }}
                </span>
              </div>
            </template>
            <span v-else class="muted">—</span>
          </td>
          <td class="col-num" :class="row.metrics.income === null ? 'muted' : 'up'">
            {{ row.metrics.income === null ? '—' : fmtMoney(row.metrics.income, displayCurrencyCode) }}
          </td>
          <td class="col-num" :class="row.metrics.profit === null ? 'muted' : row.metrics.profit >= 0 ? 'up' : 'down'">
            {{ row.metrics.profit === null ? '—' : fmtMoney(row.metrics.profit, displayCurrencyCode) }}
          </td>
          <td class="col-num" :class="row.metrics.expense !== null && row.metrics.expense > 0 ? 'down' : 'muted'">
            {{ row.metrics.expense === null ? '—' : fmtMoney(row.metrics.expense, displayCurrencyCode) }}
          </td>
          <td class="col-num">{{ row.avgIncome === null ? '—' : fmtMoney(row.avgIncome, displayCurrencyCode) }}</td>
          <td class="col-num">{{ row.avgProfit === null ? '—' : fmtMoney(row.avgProfit, displayCurrencyCode) }}</td>
        </tr>
        <tr v-if="row.period === expandedPeriod" class="row-detail">
          <td colspan="7">
            <PeriodBreakdown :params="{ period: row.period, ...breakdownParams }" />
          </td>
        </tr>
        </template>
        <tr
            v-for="row in forecastEntries"
            :key="`forecast-${row.period}`"
            class="row-forecast"
        >
          <td>
            {{ fmtPeriod(row.period, groupBy) }}
            <span class="badge-forecast" :title="HINT_FORECAST">Forecast</span>
          </td>
          <td class="col-num">{{ fmtMoney(row.balance.value, displayCurrencyCode) }}</td>
          <td class="col-num">{{ fmtMoney(row.income.value, displayCurrencyCode) }}</td>
          <td class="col-num">{{ fmtMoney(row.profit.value, displayCurrencyCode) }}</td>
          <td class="col-num">{{ fmtMoney(row.derived_expense.value, displayCurrencyCode) }}</td>
          <td class="col-num muted">—</td>
          <td class="col-num muted">—</td>
        </tr>
      </template>
    </BaseDataTable>

    <button
        v-if="isAllMode && rateCoverage && Object.keys(rateCoverage.currencies).length"
        class="btn btn--ghost rate-toggle"
        :aria-expanded="showRateDetails"
        @click="showRateDetails = !showRateDetails"
    >
      <PhArrowsClockwise :size="13" weight="bold"/>
      Exchange rates
      <span v-if="rateCoverage.conversion_available" class="chip chip--income">up to date</span>
      <span v-else class="chip chip--warn">issues</span>
      <PhCaretDown :size="11" weight="bold" :class="{ 'rot-180-on': showRateDetails }"/>
    </button>

    <BaseCard v-if="isAllMode && showRateDetails && rateCoverage">
      <div class="stack rate-grid">
        <div v-for="(entry, code) in rateCoverage.currencies" :key="code" class="row rate-row">
          <span class="num rate-pair">1 {{ code }}</span>
          <span class="muted rate-eq">=</span>
          <span class="num rate-rate" :class="{ 'down': !entry.rate }">
            {{ entry.rate ? fmtRate(Number(entry.rate)) : '?' }} {{ rateCoverage.base_currency }}
          </span>
          <span class="chip" :class="{
            'chip--income': entry.status === 'ok',
            'chip--warn': entry.status === 'stale',
            'chip--expense': entry.status === 'missing'
          }">{{ entry.status }}</span>
          <RouterLink
              v-if="refs.currencyByCode(String(code))"
              :to="{ path: '/references', query: { openRates: refs.currencyByCode(String(code))!.id } }"
              class="btn btn--sm btn--ghost rate-set-btn"
          >Set rate
          </RouterLink>
        </div>
      </div>
    </BaseCard>
  </div>
</template>

<style scoped>
.filter-note { margin: 8px 0 0; font-size: 13px; }

.trend-empty { padding: 32px 22px; text-align: center; }

.filter-card {
  padding: 14px 16px;
}

.getting-started {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.gs-title {
  font-family: var(--font-display);
  font-size: 24px;
  font-weight: 600;
  letter-spacing: -0.02em;
  margin: 6px 0 0;
}

.gs-lead {
  font-size: 13px;
  line-height: 1.65;
  max-width: 62ch;
  margin: 8px 0 0;
}

.gs-steps {
  display: flex;
  flex-direction: column;
  gap: 10px;
  list-style: none;
  margin: 0;
  padding: 0;
  counter-reset: none;
}

.gs-step {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 14px 16px;
  border: 1px solid var(--hairline);
  border-radius: var(--r-inner);
  background: var(--surface-2);
}

.gs-step-num {
  display: grid;
  place-items: center;
  width: 26px;
  height: 26px;
  flex-shrink: 0;
  border-radius: var(--r-pill);
  background: var(--surface);
  border: 1px solid var(--hairline-strong);
  font-size: 12px;
  font-weight: 600;
  color: var(--ink-3);
  font-variant-numeric: tabular-nums;
}

.gs-step--done .gs-step-num {
  background: var(--accent-soft);
  border-color: transparent;
  color: var(--accent-ink);
}

.gs-step-body {
  min-width: 0;
  flex: 1;
}

.gs-step-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  font-size: 14px;
  font-weight: 600;
}

.gs-step-chip {
  text-transform: uppercase;
  letter-spacing: 0.06em;
  font-size: 10px;
}

.gs-step-text {
  font-size: 12px;
  line-height: 1.6;
  margin: 4px 0 0;
}

.gs-step-link {
  flex-shrink: 0;
  text-decoration: none;
}

@media (max-width: 640px) {
  .gs-step {
    flex-wrap: wrap;
  }

  .gs-step-link {
    margin-left: 40px;
  }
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

.balance-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 2px;
  font-variant-numeric: tabular-nums;
}

.row-highlighted {
  background: var(--accent-soft);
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
  background: var(--accent-soft);
  border-radius: var(--r-pill);
  vertical-align: middle;
}

.row-expandable {
  cursor: pointer;
}

.row-toggle {
  border: none;
  background: none;
  padding: 0 6px 0 0;
  cursor: pointer;
  color: inherit;
  line-height: 0;
}

.row-toggle:focus-visible {
  outline: none;
  box-shadow: var(--focus-ring);
  border-radius: var(--r-pill);
}

@media (hover: hover) {
  .row-expandable:hover {
    background: var(--surface-hover);
  }
}

.row-open {
  background: var(--surface-2);
}

.row-caret {
  color: var(--ink-4);
  margin-right: 6px;
  transition: transform var(--t-fast) var(--ease);
}

.row-caret--open {
  transform: rotate(90deg);
}

.row-detail > td {
  background: var(--surface-2);
  padding: 0 18px 6px;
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
  background: var(--surface-2);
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

.ccy-arrow {
  font-size: 14px;
  color: var(--ink-4);
}

.warning-card {
  background: var(--warning-soft);
  border-color: transparent;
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

.warning-link {
  margin-left: auto;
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

.hero-breakdown {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--hairline);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.accounts-caret {
  transition: transform var(--t-fast) var(--ease);
}

.accounts-caret--open {
  transform: rotate(90deg);
}

.hero-breakdown-row {
  display: grid;
  grid-template-columns: 14px 1fr auto auto;
  align-items: center;
  gap: 10px;
  font-size: 13px;
}

.hero-breakdown-label {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.hero-breakdown-amt {
  font-weight: 500;
}

.hero-breakdown-date {
  font-size: 11px;
}

.trend-card {
  padding: 18px 22px 8px;
}

.trend-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.forecast-note {
  margin: 10px 2px 0;
  font-size: 11px;
  line-height: 1.5;
}
.row-forecast > td {
  color: var(--ink-3);
  background: var(--surface-2);
  font-style: italic;
}
.row-forecast:first-of-type > td {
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
  background: var(--surface-1);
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
  font-size: 13px;
}

.donut-row-name {
  gap: 8px;
  min-width: 0;
  overflow: hidden;
}

.donut-total {
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--hairline);
  font-weight: 600;
}

.rate-toggle {
  align-self: flex-start;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-3);
}

.rot-180-on {
  transform: rotate(180deg);
  transition: transform var(--t-fast) var(--ease);
}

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
