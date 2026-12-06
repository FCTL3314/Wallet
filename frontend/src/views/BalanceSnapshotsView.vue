<script setup lang="ts">
import { ref, computed, useTemplateRef, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ReconciliationForm from '../components/ReconciliationForm.vue'
import ReconciliationReport from '../components/ReconciliationReport.vue'
import type { Reconciliation, ReconciliationDraft, ReconciliationReview } from '../types/reconciliation'
import { balanceSnapshotsApi, type BalanceSnapshot, type BalanceSnapshotCreate } from '../api/balanceSnapshots'
import { getErrorMessage } from '../api/errors'
import {
  analyticsApi,
  type BalanceByStorageEntry,
  type BalanceByStorageAccount,
  type BalanceBreakdownItem,
  type GroupBy,
  type SnapshotTimelineEntry,
} from '../api/analytics'
import { useReferencesStore } from '../stores/references'
import { useNotificationsStore } from '../stores/notifications'
import { fmtAmount, fmtMoney, fmtPeriod, fmtSignedMoney, fmtDate, localDateStr, parseDate } from '../utils/format'
import { useCrudModal } from '../composables/useCrudModal'
import { useAsync } from '../composables/useAsync'
import { useCreateShortcut } from '../composables/useCreateShortcut'
import { useDateRange } from '../composables/useDateRange'
import BaseModal from '../components/BaseModal.vue'
import BaseDataTable from '../components/BaseDataTable.vue'
import BaseCard from '../components/BaseCard.vue'
import BaseStatCard from '../components/BaseStatCard.vue'
import GrowthBadge from '../components/GrowthBadge.vue'
import BaseButton from '../components/BaseButton.vue'
import EditDeleteActions from '../components/EditDeleteActions.vue'
import PeriodFilterBar from '../components/PeriodFilterBar.vue'
import { useSuccessAnimation } from '../composables/useSuccessAnimation'
import {
  PhBank,
  PhCaretDown,
  PhCoins,
  PhCreditCard,
  PhMoney,
  PhPlus,
  PhSliders,
  PhSparkle,
  PhVault,
  PhWallet,
} from '@phosphor-icons/vue'
import { currenciesApi, storageLocationsApi, storageAccountsApi, type RateInfo } from '../api/references'
import { usePreferredCurrency } from '../composables/useConversionTarget'
import { convertCurrencyTotals, formatFreshness, locationKind, type LocationKind } from '../features/dashboard/model/overview'
import QuickSetupModal from '../components/QuickSetupModal.vue'

const LOCATION_ICONS: Record<LocationKind, unknown> = {
  bank: PhBank,
  cash: PhMoney,
  card: PhCreditCard,
  crypto: PhCoins,
  savings: PhVault,
  wallet: PhWallet,
}

const HINT_TOTAL_BALANCE = 'Each account contributes its most recent balance across all dates, independent of the history filter below.'

const refs = useReferencesStore()
const notifications = useNotificationsStore()
const baseCurrency = usePreferredCurrency()
const todayIso = computed(() => localDateStr())
const needsSetup = computed(() => refs.loaded && !refs.storageAccounts.length)
const showQuickSetup = ref(false)
const historyTab = ref<'timeline' | 'table'>('timeline')
const latestRates = ref<Record<number, RateInfo>>({})
const { spawn } = useSuccessAnimation()
const addBtnRef = useTemplateRef<HTMLElement>('addBtn')
const {data: balances, execute: loadBalances, error: balancesError} = useAsync(async () => (await analyticsApi.balanceBreakdown()).data)

async function loadRates() {
  if (!baseCurrency.value || refs.currencies.length < 2) {
    latestRates.value = {}
    return
  }
  try {
    latestRates.value = (await currenciesApi.ratesAll(baseCurrency.value)).data
  } catch {
    latestRates.value = {}
  }
}

watch([baseCurrency, () => refs.currencies.length], loadRates, { immediate: true })

const convertedTotal = computed(() =>
  convertCurrencyTotals(
    balances.value?.totals ?? {},
    refs.currencies,
    latestRates.value,
    baseCurrency.value,
  ),
)

function iconForLocation(name: string) {
  return LOCATION_ICONS[locationKind(name)]
}

const allCurrencies = computed(() => {
  const seen = new Set<string>()
  for (const row of storageData.value) {
    for (const cur of Object.keys(row.totals)) seen.add(cur)
  }
  return [...seen]
})

const allAccounts = computed(() => {
  const map = new Map<string, BalanceByStorageAccount>()
  for (const row of storageData.value) {
    for (const acc of row.accounts) {
      if (!map.has(acc.name)) map.set(acc.name, acc)
    }
  }
  return [...map.values()]
})

function accountCell(row: BalanceByStorageEntry, name: string): string {
  const acc = row.accounts.find(a => a.name === name)
  if (!acc) return '—'
  return fmtMoney(acc.amount, acc.currency)
}

const groupBy = ref<GroupBy>('month')
const { dateFrom, dateTo, activePreset, allRange, initRange } = useDateRange('YTD')

type EditableSnapshot = Omit<BalanceSnapshot, 'amount'> & { amount: number | string }

const formErrors = computed(() => ({
  amount: form.value.amount !== '' && Number.isFinite(Number(form.value.amount)) ? null : 'Enter an amount',
}))

const amountFieldLabel = computed(() => {
  const code = accountCurrency(form.value.storage_account_id)
  return code ? `Amount (${code})` : 'Amount'
})

const {
  showModal,
  removingId,
  touchedFields,
  saving,
  dirty,
  saveError,
  form,
  openEdit,
  save: crudSave,
  remove: crudRemove,
} = useCrudModal<EditableSnapshot, BalanceSnapshotCreate>({
  defaultForm: () => ({
    storage_account_id: refs.storageAccounts[0]?.id || 0,
    date: localDateStr(),
    amount: '',
  }),
  toForm: (snap) => ({
    storage_account_id: snap.storage_account_id,
    date: snap.date,
    amount: snap.amount,
  }),
  onCreate: async (data) => {
    const { data: result } = await balanceSnapshotsApi.create(data)
    return result
  },
  onUpdate: async (id, data) => {
    const { data: result } = await balanceSnapshotsApi.update(id, data)
    return result
  },
  onDelete: async (id) => {
    await balanceSnapshotsApi.delete(id)
  },
  afterSave: async (_, snapshot) => {
    await refreshAfterMutation()
    if (snapshot.date < dateFrom.value || snapshot.date > dateTo.value) {
      notifications.add({ type: 'success', title: 'Balance saved', message: 'This date is outside the selected period. Choose All time to see it in the timeline.' })
    }
  },
  afterDelete: refreshAfterMutation,
})

const openTimelineDates = ref<Set<string>>(new Set())

function toggleTimelineDate(d: string) {
  const s = new Set(openTimelineDates.value)
  if (s.has(d)) s.delete(d)
  else s.add(d)
  openTimelineDates.value = s
}

function snapshotOf(entryDate: string, row: SnapshotTimelineEntry['rows'][number]): EditableSnapshot | null {
  if (row.snapshot_id === null) return null
  return {
    id: row.snapshot_id,
    storage_account_id: row.account_id,
    date: entryDate,
    amount: row.amount_text,
  }
}

function dateParts(d: string): { day: string; month: string; year: string } {
  const dt = parseDate(d)
  return {
    day: String(dt.getDate()),
    month: dt.toLocaleString('en-US', { month: 'short' }),
    year: String(dt.getFullYear()),
  }
}

function accountCurrency(accountId: number): string {
  const acc = refs.storageAccounts.find((a) => a.id === accountId)
  if (!acc) return ''
  return refs.currencyById(acc.currency_id)?.code ?? ''
}

interface LocationCard {
  id: number
  name: string
  accounts: { id: number; ccy: string; name: string; tracked: boolean; latest: BalanceBreakdownItem | undefined }[]
}

const latestBalances = computed(
  () => new Map(balances.value?.accounts.map(b => [b.account_id, b])),
)

const locationCards = computed<LocationCard[]>(() =>
  refs.storageLocations.map((loc) => {
    const accounts = refs.storageAccounts
      .filter((a) => a.storage_location_id === loc.id)
      .map((a) => {
        const cur = refs.currencyById(a.currency_id)
        return {
          id: a.id,
          tracked: a.track_balance,
          ccy: cur?.code ?? '?',
          name: cur?.name ?? cur?.code ?? '?',
          latest: latestBalances.value.get(a.id),
        }
      })
    return { id: loc.id, name: loc.name, accounts }
  }),
)

const newLocationName = ref('')
const showNewLocationDialog = ref(false)
const setupSaving = ref(false)
const setupError = ref('')

function openNewLocation() {
  newLocationName.value = ''
  setupError.value = ''
  showNewLocationDialog.value = true
}

async function createLocation() {
  const name = newLocationName.value.trim()
  if (!name || setupSaving.value) return
  setupError.value = ''
  setupSaving.value = true
  try {
    const { data } = await storageLocationsApi.create({ name })
    refs.storageLocations.push(data)
    showNewLocationDialog.value = false
  } catch (error) {
    setupError.value = getErrorMessage(error)
  } finally {
    setupSaving.value = false
  }
}

const showNewAccountDialog = ref(false)
const newAccountLocationId = ref<number | null>(null)
const newAccountCurrencyId = ref<number | null>(null)

const newAccountLocationName = computed(
  () => refs.storageLocations.find((l) => l.id === newAccountLocationId.value)?.name ?? '',
)

const availableCurrenciesForNewAccount = computed(() => {
  const taken = new Set(
    refs.storageAccounts
      .filter((a) => a.storage_location_id === newAccountLocationId.value)
      .map((a) => a.currency_id),
  )
  return refs.currencies.filter((c) => !taken.has(c.id))
})

function openNewAccount(locationId: number) {
  newAccountLocationId.value = locationId
  const options = availableCurrenciesForNewAccount.value
  newAccountCurrencyId.value = options.length === 1 ? options[0]!.id : null
  setupError.value = ''
  showNewAccountDialog.value = true
}

async function createAccount() {
  const locationId = newAccountLocationId.value
  const currencyId = newAccountCurrencyId.value
  if (!locationId || !currencyId || setupSaving.value) return
  setupSaving.value = true
  setupError.value = ''
  try {
    const { data } = await storageAccountsApi.create({ storage_location_id: locationId, currency_id: currencyId })
    refs.storageAccounts.push(data)
    showNewAccountDialog.value = false
  } catch (error) {
    setupError.value = getErrorMessage(error)
  } finally {
    setupSaving.value = false
  }
}

const distinctSnapshotDates = computed(() => timeline.value.length)
const totalKpiCount = computed(() =>
  timeline.value.reduce((sum, entry) => sum + entry.captured_count, 0),
)

const totalEntries = computed(() =>
  Object.entries(balances.value?.totals ?? {})
    .map(([code, amount]) => ({ code, amount }))
    .sort((a, b) => a.code.localeCompare(b.code)),
)

const reconciliationDraft = ref<ReconciliationDraft | null>(null)
const reportVisible = ref(false)
const savedReview = ref<Reconciliation | null>(null)
const requestedReview = ref<ReconciliationReview>({})
const completeOnLoad = ref(false)
const {
  data: review, loading: reviewLoading, error: reviewError, execute: loadReview,
} = useAsync(async () => {
  const { date, from, currency } = requestedReview.value
  return (await balanceSnapshotsApi.reconciliation(date, from, currency)).data
})
const trackedAccounts = computed(() => refs.storageAccounts.filter(account => account.track_balance))
const displayedReview = computed(() => savedReview.value ?? review.value)

function openCreate(accountId?: number, atDate = localDateStr()) {
  if (refs.storageAccounts.length) reconciliationDraft.value = { accountId, date: atDate }
}

function openReport(atDate?: string, from?: string, currency?: string, complete = false) {
  savedReview.value = null
  requestedReview.value = { date: atDate, from, currency }
  completeOnLoad.value = complete
  reportVisible.value = true
  loadReview()
}

function completeReport(date: string, accountId?: number) {
  const report = displayedReview.value
  if (!report) return
  reportVisible.value = false
  reconciliationDraft.value = {
    date, accountId,
    returnTo: { date: report.date, from: report.previous_date ?? undefined, currency: report.reporting_currency ?? undefined },
  }
}

watch(review, report => {
  if (!report || !completeOnLoad.value || !reportVisible.value) return
  completeOnLoad.value = false
  if (report.recorded_count < report.tracked_count) completeReport(report.date)
})

function closeDraft() {
  const returnTo = reconciliationDraft.value?.returnTo
  reconciliationDraft.value = null
  if (returnTo) openReport(returnTo.date, returnTo.from, returnTo.currency)
}

async function onReconciled(result: Reconciliation) {
  const returnTo = reconciliationDraft.value?.returnTo
  reconciliationDraft.value = null
  if (returnTo) {
    openReport(returnTo.date, returnTo.from, returnTo.currency)
  } else {
    savedReview.value = result
    reportVisible.value = true
  }
  notifications.add({ type: 'success', title: 'Balances saved', message: fmtDate(result.date) })
  if (addBtnRef.value) {
    const rect = addBtnRef.value.getBoundingClientRect()
    spawn({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 })
  }
  await refreshAfterMutation()
}

const route = useRoute()
const router = useRouter()
watch(() => route.query.review, param => {
  if (typeof param !== 'string') return
  const query = { ...route.query }
  const from = typeof query.from === 'string' ? query.from : undefined
  const currency = typeof query.convert_to === 'string' ? query.convert_to : undefined
  const complete = query.complete === '1'
  delete query.review
  delete query.from
  delete query.convert_to
  delete query.complete
  router.replace({ path: route.path, query })
  openReport(param === 'latest' ? undefined : param, from, currency, complete)
}, { immediate: true })

async function save() {
  if (formErrors.value.amount) {
    touchedFields.value = new Set([...touchedFields.value, 'amount'])
    return
  }
  await crudSave()
}

const {data: history, loading, error, execute: load} = useAsync(async () => {
  const params = {date_from: dateFrom.value, date_to: dateTo.value, group_by: groupBy.value}
  const [storage, timeline] = await Promise.all([
    analyticsApi.balanceByStorage(params),
    analyticsApi.snapshotTimeline({date_from: params.date_from, date_to: params.date_to}),
  ])
  return {storage: storage.data, timeline: timeline.data}
})
const storageData = computed(() => history.value?.storage ?? [])
const timeline = computed(() => history.value?.timeline ?? [])

async function refreshAfterMutation() {
  const previous = [dateFrom.value, dateTo.value]
  await Promise.all([loadBalances(), initRange()])
  if (dateFrom.value === previous[0] && dateTo.value === previous[1]) await load()
}

useCreateShortcut(() => refs.loaded, openCreate)
onMounted(() => {
  loadBalances()
  initRange()
})
watch([dateFrom, dateTo, groupBy], load, {immediate: true})
</script>

<template>
  <div class="sections">
  <div v-if="!needsSetup" class="card balances-top">
    <div class="balances-top-main">
      <div class="kpis balances-kpis">
        <BaseStatCard flat label="Current total balance" :hint="HINT_TOTAL_BALANCE">
          <template v-if="convertedTotal.total !== null && baseCurrency && totalEntries.length > 1">
            <div class="stat-value balances-hero-val">
              <span class="stat-currency">{{ baseCurrency }}</span>{{ fmtAmount(convertedTotal.total) }}
            </div>
            <div v-if="convertedTotal.shares.length > 1" class="alloc-bar balances-alloc" aria-hidden="true">
              <span
                v-for="share in convertedTotal.shares"
                :key="share.code"
                class="alloc-seg"
                :style="{ width: `${share.pct}%`, background: share.color }"
              />
            </div>
            <div class="alloc-legend">
              <span v-for="entry in totalEntries" :key="entry.code" class="alloc-item num">
                {{ fmtMoney(entry.amount, entry.code) }}
              </span>
            </div>
          </template>
          <template v-else-if="!totalEntries.length">
            <div class="stat-value">—</div>
            <div class="stat-foot"><span class="muted">No balances recorded yet</span></div>
          </template>
          <template v-else-if="totalEntries.length === 1">
            <div class="stat-value">
              <span class="stat-currency">{{ totalEntries[0]?.code }}</span>{{ fmtAmount(totalEntries[0]?.amount ?? 0) }}
            </div>
          </template>
          <template v-else>
            <div class="totals-list">
              <div v-for="entry in totalEntries" :key="entry.code" class="totals-row">
                <span class="totals-code">{{ entry.code }}</span>
                <span class="num totals-amount">{{ fmtAmount(entry.amount) }}</span>
              </div>
            </div>
          </template>
        </BaseStatCard>
      </div>
    </div>
    <div class="reconcile-actions">
      <div ref="addBtn" data-onboarding="add-snapshot-btn">
        <BaseButton variant="primary" :disabled="!trackedAccounts.length" @click="openCreate()">Update balances</BaseButton>
      </div>
      <BaseButton v-if="balances?.accounts.length" @click="openReport()">Latest balance check</BaseButton>
      <RouterLink to="/references?tab=accounts" class="btn btn--ghost">
        <PhSliders :size="15" weight="duotone" aria-hidden="true" />
        Manage tracking
      </RouterLink>
    </div>
  </div>

  <BaseCard v-if="balancesError || error" role="alert">
    <div class="row-between">
      <span>{{ balancesError || error }}</span>
      <button class="btn btn--sm" @click="refreshAfterMutation">Retry</button>
    </div>
  </BaseCard>
  <BaseCard v-if="needsSetup">
    <div class="empty">
      <div class="empty-illust"><PhWallet :size="34" weight="duotone" /></div>
      <p class="empty-title">Track your first balance</p>
      <p class="empty-sub">Create a bank or wallet account, then record how much it holds on a given date.</p>
      <div class="empty-actions">
        <button type="button" class="btn btn--primary" @click="showQuickSetup = true">
          <PhSparkle :size="16" weight="duotone" aria-hidden="true" />
          Quick setup (1 step)
        </button>
        <RouterLink to="/references?tab=accounts" class="btn">Manual setup</RouterLink>
      </div>
    </div>
  </BaseCard>

  <div v-if="!needsSetup" class="locations-grid">
    <div v-for="loc in locationCards" :key="loc.id" class="card location-card">
      <div class="row-between location-card-head">
        <div class="row">
          <span class="location-icon"><component :is="iconForLocation(loc.name)" :size="17" weight="duotone" aria-hidden="true" /></span>
          <span class="location-name">{{ loc.name }}</span>
        </div>
        <span class="muted location-acc-count">{{ loc.accounts.length }} {{ loc.accounts.length === 1 ? 'acct' : 'accts' }}</span>
      </div>
      <div class="stack location-accounts">
        <div v-if="!loc.accounts.length" class="muted location-empty">No accounts yet</div>
        <div
          v-for="acc in loc.accounts"
          :key="acc.id"
          class="row-between location-acc-row"
          :class="{ 'location-acc-row--muted': !acc.tracked || (acc.latest && acc.latest.latest_snapshot_amount === 0) }"
        >
          <div class="location-acc-detail">
            <span class="location-acc-title">
              <span class="location-ccy-tag">{{ acc.ccy }}</span>
              <span v-if="!acc.tracked" class="chip location-income-chip">Income only</span>
            </span>
            <small v-if="acc.latest" class="muted">{{ formatFreshness(acc.latest.latest_snapshot_date, todayIso) }} · {{ fmtDate(acc.latest.latest_snapshot_date) }}</small>
            <small v-else-if="!acc.tracked" class="muted">Excluded from balance checks</small>
            <small v-else class="muted">{{ balances ? 'No balance recorded' : balancesError ? 'Balance unavailable' : 'Loading balance…' }}</small>
          </div>
          <span v-if="acc.latest" class="num location-acc-val">{{ fmtMoney(acc.latest.latest_snapshot_amount, acc.ccy) }}</span>
          <button v-if="acc.tracked" type="button" class="record-balance" :aria-label="`Record balance for ${loc.name} ${acc.ccy}`" @click="openCreate(acc.id)">Update</button>
        </div>
      </div>
      <button
        type="button"
        class="location-add-acc"
        :aria-label="`Add an account to ${loc.name}`"
        @click="openNewAccount(loc.id)"
      >
        <PhPlus :size="13" weight="bold" />
        <span>Add account</span>
      </button>
    </div>
    <button
      class="card location-add"
      type="button"
      @click="openNewLocation"
    >
      <PhPlus :size="18" weight="bold" />
      <span>New bank or wallet</span>
    </button>
  </div>

  <BaseCard v-if="!needsSetup" class="history-filter-card">
    <div class="history-filter-head">
      <div>
        <div class="label">History</div>
        <div class="history-meta muted">
          {{ history ? `${distinctSnapshotDates} ${distinctSnapshotDates === 1 ? 'check date' : 'check dates'} · ${totalKpiCount} ${totalKpiCount === 1 ? 'snapshot' : 'snapshots'}` : 'Loading history…' }}
        </div>
      </div>
      <div class="segmented" role="group" aria-label="History view">
        <button type="button" :class="{ on: historyTab === 'timeline' }" :aria-pressed="historyTab === 'timeline'" @click="historyTab = 'timeline'">Timeline</button>
        <button type="button" :class="{ on: historyTab === 'table' }" :aria-pressed="historyTab === 'table'" @click="historyTab = 'table'">Month-end table</button>
      </div>
    </div>
    <PeriodFilterBar
      v-model:dateFrom="dateFrom"
      v-model:dateTo="dateTo"
      v-model:groupBy="groupBy"
      v-model:activePreset="activePreset"
      :allRange="allRange"
    />
  </BaseCard>

  <BaseDataTable v-if="!needsSetup && !error && historyTab === 'table'" :title="`Account balances at ${groupBy} end`" :loading="loading" :empty="!storageData.length" empty-message="No recorded balances for this period.">
    <template #head>
      <tr>
        <th>Period</th>
        <th v-for="cur in allCurrencies" :key="cur" class="col-num">{{ cur }} Total</th>
        <th v-for="acc in allAccounts" :key="acc.name" class="col-num">{{ acc.name }}</th>
      </tr>
    </template>
    <template #body>
      <tr
        v-for="(row, index) in storageData"
        :key="row.period"
        class="table-row"
        :style="{ '--i': String(Math.min(index, 15)) }"
      >
        <td>{{ fmtPeriod(row.period, groupBy) }}</td>
        <td v-for="cur in allCurrencies" :key="cur" class="col-num">
          <template v-if="row.totals[cur] != null">{{ fmtMoney(row.totals[cur], cur) }}</template>
          <template v-else>—</template>
        </td>
        <td v-for="col in allAccounts" :key="col.name" class="col-num">{{ accountCell(row, col.name) }}</td>
      </tr>
    </template>
  </BaseDataTable>

  <BaseCard v-if="!needsSetup && !error && historyTab === 'timeline' && !loading && !timeline.length">
    <p class="muted" style="margin: 0; text-align: center; padding: 18px 0;">No balance checks recorded for this period. Try choosing All time or click Update balances.</p>
  </BaseCard>

  <BaseCard v-if="historyTab === 'timeline' && timeline.length" class="card--flush snap-timeline-card">
    <div class="snap-header">
      <div>
        <div class="label">History</div>
        <div class="snap-subtitle">Snapshot timeline</div>
        <div class="muted snap-hint">Choose a date to see or edit its recorded balances. An account’s first balance counts as opening capital.</div>
      </div>
    </div>
    <div class="snap-timeline">
      <div
        v-for="(set, i) in timeline"
        :key="set.date"
        class="snap-set"
        :class="{ 'snap-set--open': openTimelineDates.has(set.date) }"
      >
        <button class="snap-head" :aria-expanded="openTimelineDates.has(set.date)" @click="toggleTimelineDate(set.date)">
          <span class="snap-rail">
            <span class="snap-dot" />
            <span v-if="i < timeline.length - 1" class="snap-line" />
          </span>
          <div class="snap-date">
            <span class="snap-day">{{ dateParts(set.date).day }}</span>
            <span class="snap-month">{{ dateParts(set.date).month }}</span>
            <span class="snap-year">{{ dateParts(set.date).year }}</span>
          </div>
          <div class="snap-meta">
            <span class="snap-locs">
              <span v-for="loc in set.locations" :key="loc" class="snap-loc-chip">{{ loc }}</span>
            </span>
            <span class="muted snap-meta-count">{{ set.captured_count }} {{ set.captured_count === 1 ? 'balance' : 'balances' }} recorded</span>
          </div>
          <div class="snap-total">
            <div v-for="c in set.currencies" :key="c.code" class="snap-ccy-line">
              <span class="muted snap-ccy-code">{{ c.code }}</span>
              <span class="num snap-total-num">{{ fmtAmount(c.total) }}</span>
              <GrowthBadge v-if="c.delta !== null" :delta="c.delta" :show-icon="false">
                {{ fmtSignedMoney(c.delta, c.code) }}
                <span v-if="c.delta_pct !== null" class="snap-delta-pct">·
                  {{ c.delta_pct >= 0 ? '+' : '' }}{{ c.delta_pct.toFixed(1) }}%
                </span>
              </GrowthBadge>
              <span v-if="c.opening_capital" class="muted snap-opening">
                {{ fmtSignedMoney(c.opening_capital, c.code) }} opening
              </span>
            </div>
          </div>
          <div class="snap-actions">
            <span class="snap-chevron"><PhCaretDown :size="14" /></span>
          </div>
        </button>
        <div v-if="openTimelineDates.has(set.date)" class="snap-body">
          <div class="history-actions">
            <BaseButton size="sm" @click="openReport(set.date)">View reconciliation</BaseButton>
            <BaseButton size="sm" @click="openCreate(undefined, set.date)">Edit balances</BaseButton>
          </div>
          <div class="snap-grid">
            <div
              v-for="r in set.rows"
              :key="r.account_id"
              class="snap-cell"
              :class="{
                'snap-cell--carried': r.snapshot_id === null,
                'snap-cell--removing': r.snapshot_id !== null && r.snapshot_id === removingId,
              }"
            >
              <div class="snap-cell-head">
                <span class="snap-cell-icon"><PhWallet :size="14" /></span>
                <div class="stack snap-cell-meta">
                  <span class="snap-cell-name">{{ r.label }}</span>
                </div>
              </div>
              <div class="snap-cell-foot">
                <div class="snap-cell-amt">
                  <span class="num">{{ fmtMoney(r.amount, r.currency) }}</span>
                  <span v-if="r.snapshot_id === null" class="muted snap-cell-since">
                    last recorded {{ fmtDate(r.since) }}
                  </span>
                  <span v-else-if="r.is_opening_capital" class="muted snap-cell-since">
                    first tracked here
                  </span>
                </div>
                <EditDeleteActions
                  v-if="r.snapshot_id !== null"
                  :item-name="`${fmtMoney(r.amount, r.currency)} in ${r.label} on ${fmtDate(set.date)}`"
                  :deleting="r.snapshot_id === removingId"
                  @edit="openEdit(snapshotOf(set.date, r)!)"
                  @confirm="crudRemove(r.snapshot_id)"
                />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </BaseCard>
  </div>

  <ReconciliationForm v-if="reconciliationDraft" :initial-date="reconciliationDraft.date"
    :preferred-account="reconciliationDraft.accountId" :complete-missing="!!reconciliationDraft.returnTo"
    @close="closeDraft" @saved="onReconciled" />
  <BaseModal :show="reportVisible" title="Balance check summary" :show-submit="false" cancel-label="Close" @close="reportVisible = false">
    <ReconciliationReport v-if="displayedReview" :report="displayedReview" @complete="completeReport" />
    <p v-else-if="reviewLoading" role="status">Loading balance check…</p>
    <div v-else-if="reviewError" role="alert">{{ reviewError }} <BaseButton size="sm" @click="loadReview">Retry</BaseButton></div>
    <p v-else>Record a balance to start your check history.</p>
  </BaseModal>
  <QuickSetupModal :show="showQuickSetup" @close="showQuickSetup = false" @done="refreshAfterMutation" />
  <BaseModal :show="showNewLocationDialog" title="New storage location" submit-label="Add location" :dirty="!!newLocationName.trim()" :submit-disabled="!newLocationName.trim()" :submitting="setupSaving" :submit-error="setupError" @close="showNewLocationDialog = false" @submit="createLocation">
    <div class="form-group">
      <label for="new-location-name">Name</label>
      <input id="new-location-name" v-model="newLocationName" type="text" maxlength="100" placeholder="e.g. Revolut" required />
    </div>
  </BaseModal>

  <BaseModal
    :show="showNewAccountDialog"
    :submit-disabled="!newAccountCurrencyId"
    :show-submit="!!availableCurrenciesForNewAccount.length"
    :cancel-label="availableCurrenciesForNewAccount.length ? 'Cancel' : 'Close'"
    :submitting="setupSaving"
    :submit-error="setupError"
    submit-label="Add account"
    :title="`New account in ${newAccountLocationName}`"
    @close="showNewAccountDialog = false"
    @submit="createAccount"
  >
    <div class="form-group">
      <label v-if="availableCurrenciesForNewAccount.length" for="new-account-currency">Currency</label>
      <select v-if="availableCurrenciesForNewAccount.length" id="new-account-currency" v-model.number="newAccountCurrencyId" required>
        <option :value="null" disabled>Select a currency</option>
        <option v-for="cur in availableCurrenciesForNewAccount" :key="cur.id" :value="cur.id">
          {{ cur.code }}<template v-if="cur.name"> — {{ cur.name }}</template>
        </option>
      </select>
      <p v-else class="field-hint">
        {{
          refs.currencies.length
            ? 'This location already has an account in every currency you track.'
            : 'Choose a currency to use in this account.'
        }}
        <RouterLink to="/references?tab=currencies">Add a currency</RouterLink>
      </p>
    </div>
  </BaseModal>

  <BaseModal :show="showModal" :submitting="saving" :dirty="dirty" :submit-error="saveError" submit-label="Save changes" title="Edit balance snapshot" @close="showModal = false" @submit="save">
    <div class="form-group">
      <label for="snapshot-storage_account_id">Account</label>
      <select id="snapshot-storage_account_id" v-model.number="form.storage_account_id" required>
        <option v-for="acc in refs.storageAccounts" :key="acc.id" :value="acc.id">
          {{ refs.storageAccountLabel(acc) }}
        </option>
      </select>
    </div>
    <div class="form-group">
      <label for="snapshot-date">Date</label>
      <input id="snapshot-date" v-model="form.date" type="date" required />
    </div>
    <div class="form-group">
      <label for="snapshot-amount">{{ amountFieldLabel }}</label>
      <input
        id="snapshot-amount" :value="form.amount" @input="form.amount = ($event.target as HTMLInputElement).value"
        data-initial-focus
        type="number"
        step="0.00000001"
        required
        :class="{ 'input-invalid': formErrors.amount && touchedFields.has('amount') }"
        :aria-invalid="!!formErrors.amount && touchedFields.has('amount')"
        :aria-describedby="formErrors.amount && touchedFields.has('amount') ? 'snapshot-amount-error' : undefined"
        @blur="touchedFields = new Set([...touchedFields, 'amount'])"
      />
      <p v-if="formErrors.amount && touchedFields.has('amount')" id="snapshot-amount-error" class="field-error">{{ formErrors.amount }}</p>
    </div>
  </BaseModal>
</template>

<style scoped>
.balances-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 18px 24px;
  background-image: var(--glass-hero-art), radial-gradient(ellipse at top right, var(--glass-accent), transparent 72%);
}
.balances-top-main {
  flex: 1 1 280px;
  min-width: 0;
}
.balances-kpis {
  display: block;
}
.balances-hero-val {
  font-size: clamp(32px, 4vw, 44px);
}
.balances-alloc {
  max-width: 380px;
  margin-top: 4px;
}
.location-acc-count {
  font-size: 12px;
}
.location-acc-row {
  font-size: 13px;
  padding: 8px 10px;
  border-radius: var(--r-inner);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
}
.location-acc-row--muted {
  opacity: 0.68;
}
.location-acc-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.location-ccy-tag {
  font-family: var(--font-mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
}
.location-income-chip {
  font-size: 10px;
  padding: 1px 7px;
}
.history-filter-card {
  display: grid;
  gap: 14px;
}
.history-filter-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}
.history-meta {
  font-size: 13px;
  margin-top: 2px;
}
.locations-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(290px, 100%), 1fr));
  gap: var(--gap-section);
}
.location-card {
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 180px;
}
.location-card-head { gap: 10px; }
.location-card-head .row { min-width: 0; }
.location-icon {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: var(--glass-accent);
  color: var(--accent-ink);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}
.location-name {
  overflow-wrap: anywhere;
  font-weight: 600;
  font-family: var(--font-display);
  letter-spacing: -0.005em;
}
.location-accounts { gap: 8px; }
.location-acc-detail { display: grid; gap: 2px; flex: 1; min-width: 0; overflow-wrap: anywhere; }
.record-balance {
  padding: 5px 8px;
  border-radius: var(--r-pill);
  color: var(--accent-ink);
  background: var(--glass-accent);
  font-size: 12px;
  font-weight: 600;
}
.reconcile-actions, .history-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
.history-actions { margin-bottom: 12px; }
.field-hint { color: var(--ink-2); font-size: 13px; margin-top: 8px; }
.field-hint a { color: var(--accent-ink); }
@media (max-width: 640px) { .record-balance { min-height: 44px; } }
.location-acc-val { font-weight: 500; min-width: 0; overflow-wrap: anywhere; }
.location-empty {
  font-size: 12px;
  font-style: italic;
}
.location-add-acc {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: auto;
  padding: 8px 12px;
  border: 1px dashed var(--hairline-strong);
  border-radius: var(--r-inner);
  background: var(--glass-control);
  color: var(--ink-3);
  font-family: var(--font-sans);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: color var(--t-fast) var(--ease),
              border-color var(--t-fast) var(--ease),
              background var(--t-fast) var(--ease);
}
.location-add-acc:focus-visible {
  border-color: var(--accent);
  color: var(--accent-ink);
  background: var(--glass-accent);
}

.location-add {
  border: 1.5px dashed var(--hairline-strong);
  background: var(--glass-control);
  box-shadow: none;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 180px;
  color: var(--ink-3);
  cursor: pointer;
  transition: border-color var(--t-fast) var(--ease), background-color var(--t-fast) var(--ease);
  font-size: 14px;
  font-weight: 500;
  font-family: var(--font-sans);
}
.location-add:focus-visible {
  border-color: var(--accent);
  color: var(--accent-ink);
  background: var(--glass-accent);
}

@media (hover: hover) {
  .location-add-acc:hover,
  .location-add:hover {
    border-color: var(--accent);
    color: var(--accent-ink);
    background: var(--glass-accent);
  }
}

.snap-header {
  padding: 18px 22px 16px;
}
.snap-subtitle {
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 600;
  margin-top: 4px;
  letter-spacing: -0.01em;
}
.snap-hint {
  font-size: 12px;
  margin-top: 2px;
}
.snap-meta-count {
  font-size: 11px;
}
.snap-delta-pct {
  opacity: 0.7;
  margin-left: 2px;
}
.snap-opening {
  font-size: 11px;
  white-space: nowrap;
}
.snap-cell-icon {
  width: 28px;
  height: 28px;
  border-radius: 9px;
  background: var(--glass-control);
  border: 1px solid var(--hairline);
  display: grid;
  place-items: center;
  flex-shrink: 0;
  color: var(--accent-ink);
}
.snap-cell-meta { gap: 1px; min-width: 0; flex: 1; }
.snap-cell-name { font-weight: 500; font-size: 13px; overflow-wrap: anywhere; }
.snap-cell-foot {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.snap-cell--removing {
  opacity: 0;
  transform: scale(0.96);
  transition: opacity var(--t-med) var(--ease), transform var(--t-med) var(--ease);
}
</style>
