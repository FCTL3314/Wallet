<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { analyticsApi, type ExpenseTemplateItem } from '../api/analytics'
import { balanceSnapshotsApi } from '../api/balanceSnapshots'
import { useAsync } from '../composables/useAsync'
import { lastClosedMonth, monthBoundaries } from '../features/budget/model/monthComparison'
import { fmtDate, fmtMoney } from '../utils/format'
import BaseCard from './BaseCard.vue'

const props = defineProps<{ currency: string | null; planVersion: readonly ExpenseTemplateItem[] }>()
const latestMonth = lastClosedMonth()
const month = ref(latestMonth)
const dates = computed(() => monthBoundaries(month.value, latestMonth))
const { data, loading, error, execute } = useAsync(async () => {
  if (!dates.value || !props.currency) return null
  const { opening, closing } = dates.value
  const currency = props.currency
  const [plan, result] = await Promise.all([
    analyticsApi.expenseTemplate({ convert_to: currency, as_of: closing }),
    balanceSnapshotsApi.reconciliation(closing, opening, currency),
  ])
  return { plan: plan.data, check: result.data }
})

watch([dates, () => props.currency, () => props.planVersion], execute, { immediate: true })
const spending = computed(() => data.value?.check?.estimated_spending ?? null)
const difference = computed(() => {
  const plan = data.value?.plan.total
  return plan != null && spending.value !== null ? plan - spending.value : null
})
</script>

<template>
  <BaseCard title="Compare with a closed month" class="month-comparison">
    <template #actions>
      <label>Month <input v-model="month" type="month" :max="latestMonth" class="form-input-sm" /></label>
    </template>
    <p v-if="!dates">Choose a completed calendar month.</p>
    <p v-else-if="!currency">Select a reporting currency to compare your plan.</p>
    <p v-else-if="loading" role="status">Loading comparison…</p>
    <p v-else-if="error" role="alert">{{ error }} <button type="button" class="btn btn--sm" @click="execute">Retry</button></p>
    <template v-else-if="data">
      <dl class="comparison-figures">
        <div><dt>Current monthly plan</dt><dd>{{ data.plan.total == null ? '—' : fmtMoney(data.plan.total, currency) }}</dd></div>
        <div><dt>Estimated spending</dt><dd>{{ spending === null ? '—' : fmtMoney(spending, currency) }}</dd></div>
        <div><dt>{{ difference === null || difference === 0 ? 'Difference' : difference < 0 ? 'Over plan' : 'Under plan' }}</dt>
          <dd>{{ difference === null ? '—' : fmtMoney(Math.abs(difference), currency) }}</dd>
        </div>
      </dl>
      <p v-if="data.plan.total === null">Some planned amounts need a currency or exchange rate.</p>
      <p v-else-if="data.plan.stale_rates.length">Plan uses older rates for {{ data.plan.stale_rates.join(', ') }}.</p>
      <p v-if="!data.check?.tracked_count">Choose at least one account to include in balance checks.</p>
      <p v-else-if="data.check.comparable_count < data.check.tracked_count">
        {{ data.check.comparable_count }} of {{ data.check.tracked_count }} currently tracked accounts have balances on both
        {{ fmtDate(dates.opening) }} and {{ fmtDate(dates.closing) }}.
      </p>
      <p v-else-if="spending === null">The available balances and exchange rates are insufficient to estimate spending.</p>
      <RouterLink v-if="data.check?.tracked_count" :to="{ path: '/balance-snapshots', query: { review: dates.closing, from: dates.opening, convert_to: currency } }">View this month’s balance check</RouterLink>
      <RouterLink v-else to="/references?tab=accounts">Manage tracked accounts</RouterLink>
    </template>
  </BaseCard>
</template>

<style scoped>
.month-comparison :deep(.card-header) { flex-wrap: wrap; }
.month-comparison label { display: flex; align-items: center; gap: 8px; }
.month-comparison p, .comparison-figures dt { color: var(--ink-2); font-size: 13px; }
.month-comparison p { margin: 10px 0; }
.month-comparison a { display: inline-block; margin-top: 8px; color: var(--accent-ink); }
.comparison-figures { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(150px, 100%), 1fr)); gap: 14px; margin: 0; }
.comparison-figures dd { margin: 4px 0 0; font-weight: 600; font-variant-numeric: tabular-nums; }
</style>
