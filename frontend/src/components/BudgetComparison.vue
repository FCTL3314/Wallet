<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { PhCaretRight } from '@phosphor-icons/vue'
import { analyticsApi, type ExpenseTemplateItem } from '../api/analytics'
import { balanceSnapshotsApi } from '../api/balanceSnapshots'
import { useAsync } from '../composables/useAsync'
import { lastClosedMonth, monthBoundaries } from '../features/budget/model/monthComparison'
import { fmtDate, fmtMoney } from '../utils/format'
import BaseCard from './BaseCard.vue'
import BaseHint from './BaseHint.vue'

const props = defineProps<{ currency: string | null; planVersion: readonly ExpenseTemplateItem[] }>()
const latestMonth = lastClosedMonth()
const month = ref(latestMonth)
const dates = computed(() => monthBoundaries(month.value, latestMonth))

const { data, loading, error, execute } = useAsync(async () => {
  if (!dates.value || !props.currency) return null
  const { opening, closing } = dates.value
  const currency = props.currency
  const monthStart = `${month.value}-01`
  const [plan, result, summary] = await Promise.all([
    analyticsApi.expenseTemplate({ convert_to: currency, as_of: closing }),
    balanceSnapshotsApi.reconciliation(closing, opening, currency),
    analyticsApi.summary({
      date_from: monthStart,
      date_to: closing,
      group_by: 'month',
      convert_to: currency,
    }).catch(() => ({ data: null })),
  ])
  return {
    plan: plan.data,
    check: result.data,
    period: summary.data?.periods.find(entry => entry.period === monthStart) ?? summary.data?.periods[0] ?? null,
  }
})

watch([dates, () => props.currency, () => props.planVersion], execute, { immediate: true })

const spendingSource = computed<'exact' | 'monthly' | null>(() => {
  if (!data.value) return null
  if (data.value.check?.estimated_spending != null) return 'exact'
  const period = data.value.period
  if (period && period.is_measured && !period.conversion_missing?.length) return 'monthly'
  return null
})

const spending = computed(() => {
  if (spendingSource.value === 'exact') return data.value?.check?.estimated_spending ?? null
  if (spendingSource.value === 'monthly') return data.value?.period?.derived_expense ?? null
  return null
})

const planTotal = computed(() => data.value?.plan.total ?? null)

const difference = computed(() =>
  planTotal.value != null && spending.value !== null ? planTotal.value - spending.value : null,
)

const ratioPct = computed(() => {
  if (planTotal.value == null || planTotal.value <= 0 || spending.value === null) return null
  return (spending.value / planTotal.value) * 100
})

const baselineSharePct = computed(() => {
  if (planTotal.value == null || spending.value === null || spending.value <= 0) return null
  return Math.min(100, Math.round((planTotal.value / spending.value) * 100))
})

const savingsRate = computed(() => {
  const period = data.value?.period
  if (!period || !period.is_measured || period.income <= 0 || period.conversion_missing?.length) return null
  return Math.round((period.profit / period.income) * 100)
})
</script>

<template>
  <BaseCard title="Compare with actual spending" class="month-comparison">
    <template #actions>
      <div class="mc-controls">
        <span v-if="spendingSource === 'monthly'" class="chip chip--accent mc-badge">
          Monthly balances
          <BaseHint
            text="Exact month-end snapshots were not recorded for every tracked account, so this uses your calendar-month balance movement from Analytics."
            label="About monthly balance estimate"
            :size="12"
          />
        </span>
        <label class="mc-month">
          <span class="label">Month</span>
          <input v-model="month" type="month" :max="latestMonth" class="form-input-sm" />
        </label>
      </div>
    </template>

    <p v-if="!dates" class="muted">Choose a completed calendar month.</p>
    <p v-else-if="!currency" class="muted">Select a reporting currency to compare your plan.</p>
    <div v-else-if="loading" class="stack" role="status" aria-label="Loading comparison">
      <div class="skeleton-cell" style="width: 100%; height: 54px" />
    </div>
    <p v-else-if="error" role="alert">
      {{ error }} <button type="button" class="btn btn--sm" @click="execute">Retry</button>
    </p>
    <template v-else-if="data">
      <dl class="comparison-figures">
        <div class="mc-tile">
          <dt>Baseline monthly plan</dt>
          <dd class="num">{{ planTotal == null ? '—' : fmtMoney(planTotal, currency) }}</dd>
        </div>
        <div class="mc-tile">
          <dt>Estimated spending</dt>
          <dd class="num">{{ spending === null ? '—' : fmtMoney(spending, currency) }}</dd>
        </div>
        <div
          class="mc-tile"
          :class="{
            'mc-tile--good': difference !== null && difference > 0,
            'mc-tile--flex': difference !== null && difference < 0,
          }"
        >
          <dt>
            {{ difference === null || difference === 0 ? 'Difference' : difference < 0 ? 'Flexible / unbudgeted' : 'Under baseline' }}
          </dt>
          <dd class="num" :class="difference === null || difference === 0 ? '' : difference > 0 ? 'up' : 'down'">
            {{ difference === null ? '—' : fmtMoney(Math.abs(difference), currency) }}
          </dd>
        </div>
      </dl>

      <div v-if="planTotal !== null && spending !== null && ratioPct !== null" class="mc-visual">
        <template v-if="spending <= planTotal">
          <div class="bar bar--good" aria-hidden="true">
            <span :style="{ width: `${Math.min(100, ratioPct)}%` }" />
          </div>
          <div class="mc-visual-caption">
            <span><strong>{{ Math.round(ratioPct) }}%</strong> of planned baseline spent</span>
            <span v-if="savingsRate !== null" class="chip chip--income">Savings rate {{ savingsRate }}%</span>
          </div>
        </template>
        <template v-else-if="baselineSharePct !== null">
          <div class="alloc-bar mc-split-bar" aria-hidden="true">
            <span class="alloc-seg mc-seg-base" :style="{ width: `${baselineSharePct}%` }" />
            <span class="alloc-seg mc-seg-flex" :style="{ width: `${100 - baselineSharePct}%` }" />
          </div>
          <div class="mc-visual-caption">
            <div class="alloc-legend">
              <span class="alloc-item"><span class="dot mc-dot-base" />Baseline {{ baselineSharePct }}%</span>
              <span class="alloc-item"><span class="dot mc-dot-flex" />Flexible / unbudgeted {{ 100 - baselineSharePct }}%</span>
            </div>
            <span
              v-if="savingsRate !== null"
              class="chip"
              :class="savingsRate >= 0 ? 'chip--income' : 'chip--expense'"
            >Savings rate {{ savingsRate }}%</span>
          </div>
        </template>
      </div>

      <p v-if="planTotal === null" class="muted mc-note">Some planned amounts need a currency or exchange rate.</p>
      <p v-else-if="data.plan.stale_rates.length" class="muted mc-note">Plan uses older rates for {{ data.plan.stale_rates.join(', ') }}.</p>
      <p v-if="!data.check?.tracked_count && spending === null" class="muted mc-note">
        Choose at least one account to include in balance checks.
      </p>
      <p v-else-if="spending === null && data.check && data.check.comparable_count < data.check.tracked_count" class="muted mc-note">
        {{ data.check.comparable_count }} of {{ data.check.tracked_count }} tracked accounts have exact snapshots on
        {{ fmtDate(dates.opening) }} and {{ fmtDate(dates.closing) }}, and no repeat balance measurement was found for this month.
      </p>
      <p v-else-if="spending === null" class="muted mc-note">
        The available balances and exchange rates are insufficient to estimate spending for this month.
      </p>

      <div class="mc-links">
        <RouterLink
          v-if="data.check?.tracked_count"
          :to="{ path: '/balance-snapshots', query: { review: dates.closing, from: dates.opening, convert_to: currency } }"
          class="mc-link"
        >
          Inspect balance check <PhCaretRight :size="13" weight="bold" aria-hidden="true" />
        </RouterLink>
        <RouterLink v-else to="/references?tab=accounts" class="mc-link">
          Manage tracked accounts <PhCaretRight :size="13" weight="bold" aria-hidden="true" />
        </RouterLink>
        <RouterLink v-if="spendingSource === 'monthly'" to="/analytics" class="mc-link">
          Open Analytics <PhCaretRight :size="13" weight="bold" aria-hidden="true" />
        </RouterLink>
      </div>
    </template>
  </BaseCard>
</template>

<style scoped>
.month-comparison :deep(.card-header) {
  flex-wrap: wrap;
}

.mc-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.mc-badge {
  font-size: 11.5px;
  padding: 3px 9px;
}

.mc-month {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.comparison-figures {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(170px, 100%), 1fr));
  gap: 12px;
  margin: 0;
}

.mc-tile {
  padding: 13px 15px;
  border-radius: var(--r-inner);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
}

.mc-tile--good {
  background: var(--glass-income);
  border-color: transparent;
}

.mc-tile--flex {
  background: var(--glass-warning);
  border-color: transparent;
}

.mc-tile dt {
  color: var(--ink-2);
  font-size: 12px;
  font-weight: 500;
}

.mc-tile dd {
  margin: 5px 0 0;
  font-family: var(--font-display);
  font-size: 21px;
  font-weight: 600;
  letter-spacing: -0.02em;
  color: var(--ink);
}

.mc-visual {
  display: grid;
  gap: 8px;
  margin-top: 14px;
}

.mc-split-bar {
  height: 10px;
}

.mc-seg-base,
.mc-dot-base {
  background: var(--accent);
}

.mc-seg-flex,
.mc-dot-flex {
  background: var(--warning);
}

.mc-visual-caption {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
  font-size: 12.5px;
  color: var(--ink-2);
}

.mc-note {
  margin: 12px 0 0;
  font-size: 13px;
  line-height: 1.45;
}

.mc-links {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 12px;
}

.mc-link {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  font-weight: 600;
  color: var(--accent-ink);
  text-decoration: none;
}

@media (hover: hover) {
  .mc-link:hover {
    text-decoration: underline;
  }
}
</style>
