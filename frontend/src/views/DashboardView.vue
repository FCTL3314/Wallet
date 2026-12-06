<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { PhArrowDownLeft, PhPlus } from '@phosphor-icons/vue'
import { transactionsApi } from '../api/transactions'
import BaseCard from '../components/BaseCard.vue'
import DashboardActions from '../components/DashboardActions.vue'
import DashboardWealthCard from '../components/DashboardWealthCard.vue'
import GettingStartedCard from '../components/GettingStartedCard.vue'
import QuickSetupModal from '../components/QuickSetupModal.vue'
import { useAsync } from '../composables/useAsync'
import { previousMonthRange } from '../features/dashboard/model/overview'
import { useReferencesStore } from '../stores/references'
import { fmtDate, fmtMoney, fmtPeriod, localDateStr } from '../utils/format'

const refs = useReferencesStore()
const today = ref(localDateStr())
const month = computed(() => fmtPeriod(today.value))
const prevMonth = computed(() => previousMonthRange(today.value))

const showQuickSetup = ref(false)
const balanceCount = ref<number | null>(null)
const wealthKey = ref(0)

const { data: summary, error: summaryError, execute: loadSummary } = useAsync(async () => (
  await transactionsApi.summary({
    type: 'income',
    date_from: today.value.slice(0, 7) + '-01',
    date_to: today.value,
  })
).data)

const { data: prevSummary, execute: loadPrevSummary } = useAsync(async () => (
  await transactionsApi.summary({
    type: 'income',
    date_from: prevMonth.value.from,
    date_to: prevMonth.value.to,
  })
).data)

const { data: recent, error: recentError, execute: loadRecent } = useAsync(async () => (
  await transactionsApi.list({ type: 'income', date_to: today.value, sort_by: 'date', sort_order: 'desc', limit: 3 })
).data)

const noIncome = computed(() => recent.value?.length === 0)
const hasAccounts = computed(() => refs.storageAccounts.length > 0)
const hasBalances = computed(() => (balanceCount.value ?? 0) > 0)
const hasIncome = computed(() => (recent.value?.length ?? 0) > 0)

const recentEntries = computed(() => (recent.value ?? []).map(entry => ({
  id: entry.id,
  source: entry.income_source_id === null ? 'Income' : refs.incomeSourceById(entry.income_source_id)?.name ?? 'Income',
  amount: fmtMoney(entry.amount, refs.currencyById(entry.currency_id)?.code),
  account: refs.storageAccountLabelById(entry.storage_account_id),
  date: entry.date,
})))

watch(today, () => {
  prevSummary.value = null
  loadSummary()
  loadRecent()
}, { immediate: true })

watch([summary, recent], ([current, latestList]) => {
  if (current && current.totals.length === 0 && latestList && latestList.length > 0 && !prevSummary.value) {
    loadPrevSummary()
  }
})

function onSetupDone() {
  wealthKey.value += 1
  loadSummary()
  loadRecent()
}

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
    <GettingStartedCard
      v-if="refs.loaded && (balanceCount !== null || !hasAccounts) && recent !== null"
      :has-accounts="hasAccounts"
      :has-balances="hasBalances"
      :has-income="hasIncome"
      @quick-setup="showQuickSetup = true"
    />

    <DashboardWealthCard
      :key="wealthKey"
      :today="today"
      @balances-loaded="balanceCount = $event"
    />

    <DashboardActions :empty="noIncome" @quick-setup="showQuickSetup = true" />

    <div class="income-overview">
      <BaseCard title="Income this month" class="month-card">
        <template #actions>
          <span class="chip">{{ month }}</span>
        </template>
        <div v-if="summaryError" class="row-between" role="alert">
          <span>Could not load monthly income.</span>
          <button type="button" class="btn btn--sm" @click="loadSummary">Retry</button>
        </div>
        <div v-else-if="!summary" class="stack" role="status" aria-label="Loading income">
          <div class="skeleton-cell" style="width: 65%; height: 32px" />
          <div class="skeleton-cell" style="width: 40%" />
        </div>
        <template v-else-if="summary.totals.length">
          <ul class="month-totals">
            <li v-for="total in summary.totals" :key="total.currency_id" class="num">
              {{ fmtMoney(total.amount, total.currency_code) }}
            </li>
          </ul>
          <p class="muted month-count">
            {{ summary.count }} {{ summary.count === 1 ? 'payment' : 'payments' }} logged in {{ month }}
          </p>
        </template>
        <div v-else class="month-empty">
          <p class="muted">No income recorded this month.</p>
          <div v-if="prevSummary?.totals.length" class="month-prev">
            <span class="label">Last month · {{ prevMonth.label }}</span>
            <div class="month-prev-vals">
              <span v-for="item in prevSummary.totals" :key="item.currency_id" class="num">
                {{ fmtMoney(item.amount, item.currency_code) }}
              </span>
            </div>
          </div>
          <RouterLink v-if="hasAccounts" to="/transactions?create=1" class="btn btn--sm month-add-btn">
            <PhPlus :size="14" weight="bold" aria-hidden="true" />
            Log income
          </RouterLink>
        </div>
      </BaseCard>

      <BaseCard title="Recent income">
        <template #actions>
          <RouterLink to="/transactions" class="btn btn--sm">View all income</RouterLink>
        </template>
        <div v-if="recentError || refs.error" class="row-between" role="alert">
          <span>{{ recentError ? 'Could not load recent income.' : 'Could not load account details.' }}</span>
          <button type="button" class="btn btn--sm" @click="recentError ? loadRecent() : refs.fetchAll()">Retry</button>
        </div>
        <div v-else-if="!recent || !refs.loaded" class="stack" role="status" aria-label="Loading recent income">
          <div class="skeleton-cell" style="width: 100%; height: 38px" />
          <div class="skeleton-cell" style="width: 100%; height: 38px" />
        </div>
        <ul v-else-if="recentEntries.length" class="recent-income">
          <li v-for="entry in recentEntries" :key="entry.id">
            <span class="recent-icon" aria-hidden="true">
              <PhArrowDownLeft :size="16" weight="bold" />
            </span>
            <div class="entry-details">
              <strong>{{ entry.source }}</strong>
              <small>
                <span class="entry-account">{{ entry.account }}</span>
                <span aria-hidden="true"> · </span>
                <time :datetime="entry.date">{{ fmtDate(entry.date) }}</time>
              </small>
            </div>
            <span class="amount-positive num">{{ entry.amount }}</span>
          </li>
        </ul>
        <p v-else class="muted">No income recorded yet.</p>
      </BaseCard>
    </div>
  </div>

  <QuickSetupModal :show="showQuickSetup" @close="showQuickSetup = false" @done="onSetupDone" />
</template>

<style scoped>
.income-overview {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  gap: var(--gap-section);
}

.month-totals,
.recent-income {
  margin: 0;
  padding: 0;
  list-style: none;
}

.month-totals {
  display: grid;
  gap: 6px;
  color: var(--income-ink);
  font-family: var(--font-display);
  font-size: clamp(26px, 3vw, 38px);
  font-weight: 600;
  letter-spacing: -0.025em;
  line-height: 1.1;
}

.month-count {
  margin: 10px 0 0;
  font-size: 12.5px;
}

.month-empty {
  display: grid;
  gap: 12px;
  justify-items: start;
}

.month-empty p {
  margin: 0;
  font-size: 14px;
}

.month-prev {
  width: 100%;
  display: grid;
  gap: 4px;
  padding: 12px 14px;
  border-radius: var(--r-inner);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
}

.month-prev-vals {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 600;
  color: var(--ink);
}

.month-add-btn {
  margin-top: 2px;
}

.month-totals li,
.recent-income li {
  overflow-wrap: anywhere;
}

.recent-income li {
  display: flex;
  align-items: center;
  gap: 12px;
}

.recent-income li + li {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--hairline);
}

.recent-icon {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--glass-income);
  color: var(--income-ink);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.entry-details {
  flex: 1;
  min-width: 0;
  display: grid;
  gap: 2px;
}

.entry-details strong {
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink);
}

.entry-details small {
  color: var(--ink-3);
  font-size: 12.5px;
}

.entry-account {
  color: var(--ink-2);
}

@media (max-width: 900px) {
  .income-overview {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
