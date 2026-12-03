<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { transactionsApi } from '../api/transactions'
import BaseCard from '../components/BaseCard.vue'
import DashboardActions from '../components/DashboardActions.vue'
import { useAsync } from '../composables/useAsync'
import { useReferencesStore } from '../stores/references'
import { fmtDate, fmtMoney, fmtPeriod, localDateStr } from '../utils/format'

const refs = useReferencesStore()
const today = ref(localDateStr())
const month = computed(() => fmtPeriod(today.value))
const { data: summary, error: summaryError, execute: loadSummary } = useAsync(async () => (
  await transactionsApi.summary({
    type: 'income',
    date_from: today.value.slice(0, 7) + '-01',
    date_to: today.value,
  })
).data)
const { data: recent, error: recentError, execute: loadRecent } = useAsync(async () => (
  await transactionsApi.list({ type: 'income', date_to: today.value, sort_by: 'date', sort_order: 'desc', limit: 3 })
).data)

const noIncome = computed(() => recent.value?.length === 0)
const recentEntries = computed(() => (recent.value ?? []).map(entry => ({
  id: entry.id,
  source: entry.income_source_id === null ? 'Income' : refs.incomeSourceById(entry.income_source_id)?.name ?? 'Income',
  amount: fmtMoney(entry.amount, refs.currencyById(entry.currency_id)?.code),
  account: refs.storageAccountLabelById(entry.storage_account_id),
  date: entry.date,
})))

watch(today, () => {
  loadSummary()
  loadRecent()
}, { immediate: true })

let midnightTimer: ReturnType<typeof setTimeout>
function refreshDay() {
  const now = new Date()
  today.value = localDateStr(now)
  const midnight = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1)
  clearTimeout(midnightTimer)
  midnightTimer = setTimeout(refreshDay, midnight.getTime() - now.getTime())
}

onMounted(refreshDay)
onUnmounted(() => clearTimeout(midnightTimer))
</script>

<template>
  <div class="sections">
    <DashboardActions :empty="noIncome" />
    <div class="income-overview">
      <BaseCard title="Income this month">
        <p class="label month">{{ month }}</p>
        <div v-if="summaryError" class="row-between" role="alert">
          <span>Could not load monthly income.</span>
          <button type="button" class="btn btn--sm" @click="loadSummary">Retry</button>
        </div>
        <p v-else-if="!summary" class="muted" role="status">Loading income…</p>
        <ul v-else-if="summary.totals.length" class="month-totals">
          <li v-for="total in summary.totals" :key="total.currency_id" class="num">
            {{ fmtMoney(total.amount, total.currency_code) }}
          </li>
        </ul>
        <p v-else class="muted">No income recorded this month.</p>
      </BaseCard>
      <BaseCard title="Recent income">
        <template #actions>
          <RouterLink to="/transactions" class="btn btn--sm">View all income</RouterLink>
        </template>
        <div v-if="recentError || refs.error" class="row-between" role="alert">
          <span>{{ recentError ? 'Could not load recent income.' : 'Could not load account details.' }}</span>
          <button type="button" class="btn btn--sm" @click="recentError ? loadRecent() : refs.fetchAll()">Retry</button>
        </div>
        <p v-else-if="!recent || !refs.loaded" class="muted" role="status">Loading recent income…</p>
        <ul v-else-if="recentEntries.length" class="recent-income">
          <li v-for="entry in recentEntries" :key="entry.id">
            <div class="entry-details">
              <strong>{{ entry.source }}</strong>
              <small>{{ entry.account }} · <time :datetime="entry.date">{{ fmtDate(entry.date) }}</time></small>
            </div>
            <span class="amount-positive">{{ entry.amount }}</span>
          </li>
        </ul>
        <p v-else class="muted">No income recorded yet.</p>
      </BaseCard>
    </div>
  </div>
</template>

<style scoped>
.income-overview {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  gap: var(--gap-section);
}
.month { margin: 0 0 8px; }
.month-totals, .recent-income { margin: 0; padding: 0; list-style: none; }
.month-totals { display: grid; gap: 4px; color: var(--income-ink); font-size: clamp(24px, 3vw, 36px); font-weight: 600; }
.month-totals li, .recent-income li { overflow-wrap: anywhere; }
.recent-income li { display: flex; justify-content: space-between; align-items: baseline; flex-wrap: wrap; gap: 4px 12px; }
.recent-income li + li { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--hairline); }
.entry-details { display: grid; gap: 3px; }
.entry-details small { color: var(--ink-2); }
@media (max-width: 760px) {
  .income-overview { grid-template-columns: minmax(0, 1fr); }
}
</style>
