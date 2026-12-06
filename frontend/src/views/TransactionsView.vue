<script setup lang="ts">
import { ref, computed, useTemplateRef, onMounted, onUnmounted, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { storeToRefs } from 'pinia'
import {
  transactionsApi,
  type Transaction,
  type TransactionCreate,
  type TransactionFilters,
  type TransactionQueryFilters,
  type TransactionSummary,
  type TransactionSortField,
  type SortOrder,
} from '../api/transactions'
import { useReferencesStore } from '../stores/references'
import { useNotificationsStore } from '../stores/notifications'
import { fmtAmount, fmtDate, fmtMoney, localDateStr } from '../utils/format'
import type { AmountDraft } from '../types'
import { currenciesApi, incomeSourcesApi, type RateInfo } from '../api/references'
import { getErrorMessage } from '../api/errors'
import { usePreferredCurrency } from '../composables/useConversionTarget'
import { convertCurrencyTotals } from '../features/dashboard/model/overview'
import { useSuccessAnimation } from '../composables/useSuccessAnimation'
import { useTable, createColumnHelper } from '../composables/useTable'
import { useCreateShortcut } from '../composables/useCreateShortcut'
import { useCrudModal } from '../composables/useCrudModal'
import { useDateRange } from '../composables/useDateRange'
import BaseModal from '../components/BaseModal.vue'
import BaseDataTable from '../components/BaseDataTable.vue'
import BaseCard from '../components/BaseCard.vue'
import BaseStatCard from '../components/BaseStatCard.vue'
import BaseButton from '../components/BaseButton.vue'
import EditDeleteActions from '../components/EditDeleteActions.vue'
import PeriodFilterBar from '../components/PeriodFilterBar.vue'
import QuickSetupModal from '../components/QuickSetupModal.vue'
import RecentIncomeShortcuts, { type IncomePairSelection } from '../components/RecentIncomeShortcuts.vue'
import { PhPlus, PhSparkle, PhWallet } from '@phosphor-icons/vue'

const ALL_FILTER = 'all' as const
type OptionFilter = number | typeof ALL_FILTER

const PAGE_SIZE = 50

const refs = useReferencesStore()
const notifications = useNotificationsStore()
const { storageAccounts, incomeSources, loaded: refsLoaded } = storeToRefs(refs)
const { spawn } = useSuccessAnimation()
const addBtnRef = useTemplateRef<HTMLElement>('addBtn')
const sentinel = useTemplateRef<HTMLElement>('sentinel')
const amountInput = useTemplateRef<HTMLInputElement>('amountInput')

const items = ref<Transaction[]>([])
const loading = ref(false)
const pageFailed = ref(false)
const offset = ref(0)
const hasMore = ref(true)

const summary = ref<TransactionSummary | null>(null)
const summaryUnavailable = ref(false)

const { dateFrom, dateTo, activePreset, allRange, initRange } = useDateRange('All')

const sourceFilter = ref<OptionFilter>(ALL_FILTER)
const accountFilter = ref<OptionFilter>(ALL_FILTER)

const sortField = ref<TransactionSortField | undefined>(undefined)
const sortOrder = ref<SortOrder>('desc')

const hasAccounts = computed(() => storageAccounts.value.length > 0)
const needsSetup = computed(() => refsLoaded.value && !hasAccounts.value)
const showQuickSetup = ref(false)
const baseCurrency = usePreferredCurrency()
const latestRates = ref<Record<number, RateInfo>>({})
const suggestedAmount = ref<number | null>(null)
const addingInlineSource = ref(false)
const inlineSourceName = ref('')
const inlineSourceSaving = ref(false)
const inlineSourceError = ref('')

const accountOptions = computed(() =>
  storageAccounts.value.map((acc) => ({
    id: acc.id,
    label: refs.storageAccountLabel(acc),
  })),
)

const queryFilters = computed<TransactionQueryFilters>(() => {
  const source = sourceFilter.value
  const account = accountFilter.value
  return {
    type: 'income',
    ...(dateFrom.value ? { date_from: dateFrom.value } : {}),
    ...(dateTo.value ? { date_to: dateTo.value } : {}),
    ...(source !== ALL_FILTER ? { income_source_id: source } : {}),
    ...(account !== ALL_FILTER ? { storage_account_id: account } : {}),
  }
})

const hasActiveFilters = computed(
  () => activePreset.value !== 'All' || sourceFilter.value !== ALL_FILTER || accountFilter.value !== ALL_FILTER,
)

const tableEmptyMessage = computed(() => {
  if (hasActiveFilters.value) return 'No income matches the current filters.'
  return 'No income transactions yet.'
})

const filterChips = computed(() => [
  sourceFilter.value === ALL_FILTER ? '' : sourceName(sourceFilter.value),
  accountFilter.value === ALL_FILTER ? '' : refs.storageAccountLabelById(accountFilter.value),
].filter(Boolean))

const periodLabel = computed(() =>
  activePreset.value === 'All' ? 'All time' : `${fmtDate(dateFrom.value)} – ${fmtDate(dateTo.value)}`,
)

function clearFilters() {
  activePreset.value = 'All'
  dateFrom.value = allRange.value?.from ?? '2000-01-01'
  dateTo.value = allRange.value?.to ?? localDateStr()
  sourceFilter.value = ALL_FILTER
  accountFilter.value = ALL_FILTER
}

function defaultForm(): AmountDraft<TransactionCreate> {
  const account = storageAccounts.value.find(a => a.id === accountFilter.value) ?? storageAccounts.value[0]
  return {
    type: 'income',
    date: localDateStr(),
    amount: '',
    currency_id: account?.currency_id ?? 0,
    storage_account_id: account?.id ?? 0,
    income_source_id: sourceFilter.value === ALL_FILTER ? null : sourceFilter.value,
    expense_category_id: null,
    description: '',
  }
}

const {
  showModal,
  editing,
  removingId,
  newId,
  touchedFields,
  saving,
  dirty,
  saveError,
  form,
  openCreate: crudOpenCreate,
  openEdit,
  save: crudSave,
  remove: crudRemove,
} = useCrudModal<Transaction, AmountDraft<TransactionCreate>>({
  defaultForm,
  toForm: (tx) => ({ ...tx }),
  onCreate: async (data) => {
    const { data: result } = await transactionsApi.create({ ...data, amount: Number(data.amount) })
    return result
  },
  onUpdate: async (id, data) => {
    const { data: result } = await transactionsApi.update(id, { ...data, amount: Number(data.amount) })
    return result
  },
  onDelete: async (id) => {
    await transactionsApi.delete(id)
  },
  afterSave: async (isCreate, entry) => {
    await refreshAfterMutation()
    const hiddenByPeriod = entry.date < dateFrom.value || entry.date > dateTo.value
    const hiddenBySource = sourceFilter.value !== ALL_FILTER && sourceFilter.value !== entry.income_source_id
    const hiddenByAccount = accountFilter.value !== ALL_FILTER && accountFilter.value !== entry.storage_account_id
    if (hiddenByPeriod || hiddenBySource || hiddenByAccount) {
      notifications.add({ type: 'success', title: 'Income saved', message: 'This entry is outside the current filters. Choose Clear filters to see it.' })
    }
    if (isCreate && addBtnRef.value) {
      const rect = addBtnRef.value.getBoundingClientRect()
      spawn({ x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 })
    }
  },
  afterDelete: refreshAfterMutation,
})

function openCreate() {
  if (!hasAccounts.value) return
  suggestedAmount.value = null
  addingInlineSource.value = false
  inlineSourceName.value = ''
  inlineSourceError.value = ''
  crudOpenCreate()
}

useCreateShortcut(() => refsLoaded.value, openCreate)

function onAccountChange() {
  const account = storageAccounts.value.find(a => a.id === form.value.storage_account_id)
  form.value.currency_id = account?.currency_id ?? 0
}

function useIncomePair(pair: IncomePairSelection) {
  form.value.storage_account_id = pair.storage_account_id
  form.value.income_source_id = pair.income_source_id
  suggestedAmount.value = typeof pair.lastAmount === 'number' && pair.lastAmount > 0 ? pair.lastAmount : null
  onAccountChange()
  amountInput.value?.focus()
}

function applySuggestedAmount() {
  if (suggestedAmount.value === null) return
  form.value.amount = suggestedAmount.value
  suggestedAmount.value = null
}

async function createInlineSource() {
  const name = inlineSourceName.value.trim()
  if (!name || inlineSourceSaving.value) return
  inlineSourceSaving.value = true
  inlineSourceError.value = ''
  try {
    const { data } = await incomeSourcesApi.create({ name })
    refs.incomeSources.push(data)
    form.value.income_source_id = data.id
    inlineSourceName.value = ''
    addingInlineSource.value = false
  } catch (error) {
    inlineSourceError.value = getErrorMessage(error)
  } finally {
    inlineSourceSaving.value = false
  }
}

const formErrors = computed(() => ({
  amount: !Number.isFinite(form.value.amount) || Number(form.value.amount) <= 0 ? 'Enter an amount greater than zero.' : null,
}))

const amountFieldLabel = computed(() => {
  const code = refs.currencyById(form.value.currency_id)?.code
  return code ? `Amount (${code})` : 'Amount'
})

async function save() {
  if (formErrors.value.amount) {
    touchedFields.value = new Set([...touchedFields.value, 'amount'])
    return
  }
  await crudSave()
}

const colHelper = createColumnHelper<Transaction>()

const SORT_FIELD_MAP: Record<string, TransactionSortField> = {
  date: 'date',
  amount: 'amount',
  storage_account: 'storage_account',
  income_source: 'income_source',
}

const hasDescriptions = computed(() => items.value.some(entry => Boolean(entry.description?.trim())))

const txColumns = computed(() => [
  colHelper.accessor('date', {
    id: 'date',
    header: 'Date',
    enableSorting: true,
  }),
  colHelper.accessor('amount', {
    id: 'amount',
    header: 'Amount',
    enableSorting: true,
    meta: { class: 'col-num' },
  }),
  colHelper.accessor(tx => sourceName(tx.income_source_id), {
    id: 'income_source',
    header: 'Source',
    enableSorting: true,
  }),
  colHelper.accessor(tx => refs.storageAccountLabelById(tx.storage_account_id), {
    id: 'storage_account',
    header: 'Account',
    enableSorting: true,
  }),
  ...(hasDescriptions.value
    ? [colHelper.accessor('description', {
      id: 'description',
      header: 'Note',
      enableSorting: false,
    })]
    : []),
  colHelper.display({
    id: 'actions',
    header: '',
    enableSorting: false,
  }),
])

const { table, sortingState } = useTable(
  () => txColumns.value as import('../composables/useTable').ColumnDef<Transaction>[],
  items,
  { manualSorting: true, globalFilter: true },
)

let loadGen = 0
let summaryGen = 0

async function loadPage(reset = false) {
  if (reset) {
    offset.value = 0
    items.value = []
    hasMore.value = true
    loading.value = false
  }
  if (!hasMore.value || loading.value) return
  loading.value = true
  pageFailed.value = false
  const gen = ++loadGen
  const params: TransactionFilters = {
    ...queryFilters.value,
    limit: PAGE_SIZE,
    offset: offset.value,
    ...(sortField.value ? { sort_by: sortField.value, sort_order: sortOrder.value } : {}),
  }
  try {
    const { data } = await transactionsApi.list(params)
    if (gen !== loadGen) return
    items.value = reset ? data : [...items.value, ...data]
    hasMore.value = data.length === PAGE_SIZE
    offset.value += data.length
  } catch {
    if (gen === loadGen) pageFailed.value = true
  } finally {
    if (gen === loadGen) loading.value = false
  }
}

async function loadSummary() {
  const gen = ++summaryGen
  summary.value = null
  summaryUnavailable.value = false
  try {
    const { data } = await transactionsApi.summary(queryFilters.value)
    if (gen !== summaryGen) return
    summary.value = data
    summaryUnavailable.value = false
  } catch {
    if (gen !== summaryGen) return
    summary.value = null
    summaryUnavailable.value = true
  }
}

async function refreshAfterMutation() {
  const previous = [dateFrom.value, dateTo.value]
  await initRange()
  if (dateFrom.value === previous[0] && dateTo.value === previous[1]) await reload()
}

async function reload() {
  await Promise.all([loadPage(true), loadSummary()])
}

watch(
  sortingState,
  (state) => {
    const first = state[0]
    if (first && first.id in SORT_FIELD_MAP) {
      sortField.value = SORT_FIELD_MAP[first.id]
      sortOrder.value = first.desc ? 'desc' : 'asc'
    } else {
      sortField.value = undefined
      sortOrder.value = 'desc'
    }
    loadPage(true)
  },
  { deep: true },
)

watch([dateFrom, dateTo, sourceFilter, accountFilter], () => reload())

let observer: IntersectionObserver | null = null

onMounted(() => {
  reload()
  initRange()
  observer = new IntersectionObserver(
    (entries) => {
      if (entries[0]?.isIntersecting && !pageFailed.value) loadPage(false)
    },
    { rootMargin: '200px' },
  )
  if (sentinel.value) observer.observe(sentinel.value)
})

onUnmounted(() => {
  observer?.disconnect()
})

watch(sentinel, (el) => {
  if (el && observer) observer.observe(el)
})

function sourceName(id: number | null) {
  if (!id) return '—'
  return refs.incomeSourceById(id)?.name ?? '?'
}

function txAmount(tx: Transaction): string {
  return fmtMoney(tx.amount, refs.currencyById(tx.currency_id)?.code ?? null)
}

function entryName(tx: Transaction): string {
  return `${txAmount(tx)} in ${refs.storageAccountLabelById(tx.storage_account_id)} on ${fmtDate(tx.date)}`
}

const totalEntries = computed(() =>
  (summary.value?.totals ?? []).map((total) => ({
    code: total.currency_code,
    amount: total.amount,
  })),
)

watch([totalEntries, baseCurrency], async ([entries, target]) => {
  if (!target || !entries.some(entry => entry.code !== target)) {
    latestRates.value = {}
    return
  }
  try {
    latestRates.value = (await currenciesApi.ratesAll(target)).data
  } catch {
    latestRates.value = {}
  }
})

const convertedIncomeTotal = computed(() => {
  const map: Record<string, number> = {}
  for (const entry of totalEntries.value) map[entry.code] = entry.amount
  return convertCurrencyTotals(map, refs.currencies, latestRates.value, baseCurrency.value)
})

const showConvertedIncome = computed(() =>
  convertedIncomeTotal.value.total !== null &&
  !!baseCurrency.value &&
  totalEntries.value.some(entry => entry.code !== baseCurrency.value),
)

const totalCount = computed(() => summary.value?.count ?? 0)
</script>

<template>
  <div class="sections">
    <BaseCard v-if="!needsSetup">
      <PeriodFilterBar
        v-model:dateFrom="dateFrom"
        v-model:dateTo="dateTo"
        v-model:activePreset="activePreset"
        :allRange="allRange"
        :extra-filters="filterChips"
      >
        <template #middle>
          <label v-if="incomeSources.length" class="filter-field">
            <span class="label">Source</span>
            <select v-model="sourceFilter" class="form-input-sm filter-select" aria-label="Filter by income source">
              <option :value="ALL_FILTER">All</option>
              <option v-for="src in incomeSources" :key="src.id" :value="src.id">{{ src.name }}</option>
            </select>
          </label>
          <label v-if="accountOptions.length > 1" class="filter-field">
            <span class="label">Account</span>
            <select v-model="accountFilter" class="form-input-sm filter-select" aria-label="Filter by account">
              <option :value="ALL_FILTER">All</option>
              <option v-for="acc in accountOptions" :key="acc.id" :value="acc.id">{{ acc.label }}</option>
            </select>
          </label>
        </template>

        <div ref="addBtn" data-onboarding="add-income-btn">
          <BaseButton variant="primary" size="sm" :disabled="!hasAccounts" @click="openCreate">
            + Add Income
          </BaseButton>
        </div>
      </PeriodFilterBar>
    </BaseCard>

    <BaseCard v-if="needsSetup">
      <div class="empty">
        <div class="empty-illust"><PhWallet :size="34" weight="duotone" /></div>
        <p class="empty-title">Where does your income go?</p>
        <p class="empty-sub">
          Set up the account that receives your income. Each account pairs a bank or wallet with a currency.
        </p>
        <div class="empty-actions">
          <button type="button" class="btn btn--primary" @click="showQuickSetup = true">
            <PhSparkle :size="16" weight="duotone" aria-hidden="true" />
            Quick setup (1 step)
          </button>
          <RouterLink to="/references?tab=accounts" class="btn">Manual setup</RouterLink>
        </div>
      </div>
    </BaseCard>

    <div v-else class="kpis">
      <BaseStatCard label="Income" variant="income">
        <template v-if="summaryUnavailable">
          <div class="stat-value">—</div>
          <div class="stat-foot"><span class="muted">Totals unavailable</span></div>
        </template>
        <template v-else-if="!totalEntries.length">
          <div class="stat-value">—</div>
        </template>
        <template v-else-if="totalEntries.length === 1">
          <div class="stat-value">
            <span class="stat-currency">{{ totalEntries[0]?.code }}</span
            >{{ fmtAmount(totalEntries[0]?.amount ?? 0) }}
          </div>
          <div v-if="showConvertedIncome && convertedIncomeTotal.total !== null" class="stat-foot">
            <span class="muted num">≈ {{ fmtMoney(convertedIncomeTotal.total, baseCurrency) }} at latest rate</span>
          </div>
        </template>
        <template v-else>
          <div class="totals-list">
            <div v-for="entry in totalEntries" :key="entry.code" class="totals-row">
              <span class="totals-code">{{ entry.code }}</span>
              <span class="num totals-amount">{{ fmtAmount(entry.amount) }}</span>
            </div>
          </div>
          <div v-if="showConvertedIncome && convertedIncomeTotal.total !== null" class="stat-foot">
            <span class="muted num">≈ {{ fmtMoney(convertedIncomeTotal.total, baseCurrency) }} total</span>
          </div>
        </template>
      </BaseStatCard>

      <BaseStatCard label="Entries">
        <div class="stat-value">{{ summary ? totalCount : '—' }}</div>
        <div class="stat-foot">
          <span class="muted">{{ summaryUnavailable ? 'Count unavailable' : periodLabel }}</span>
        </div>
      </BaseStatCard>
    </div>

    <BaseCard v-if="pageFailed" role="alert">
      <div class="row-between"><span>Could not load income entries.</span><button class="btn btn--sm" @click="loadPage()">Retry</button></div>
    </BaseCard>
    <BaseDataTable
      v-if="!needsSetup && (!pageFailed || items.length)"
      title="Income entries"
      :table="table"
      :loading="loading && !items.length"
      :empty="!loading && !items.length"
      :empty-message="tableEmptyMessage"
      searchable
      mobile-cards
    >
      <template v-if="hasActiveFilters" #actions>
        <button type="button" class="btn btn--sm" @click="clearFilters">Clear filters</button>
      </template>
      <template #card="{ rows }">
        <li
          v-for="(row, index) in rows"
          :key="row.original.id"
          class="row-card table-row"
          :style="{ '--i': String(Math.min(index, 15)) }"
          :class="{ removing: row.original.id === removingId, 'row-new': row.original.id === newId }"
        >
          <div class="row-card-body">
            <div class="row-card-top">
              <span class="row-card-title">{{ fmtDate(row.original.date) }}</span>
              <span class="row-card-amount row-card-amount--income num">
                {{ txAmount(row.original) }}
              </span>
            </div>
            <div class="row-card-meta">
              <span>{{ refs.storageAccountLabelById(row.original.storage_account_id) }}</span>
              <template v-if="row.original.income_source_id">
                <span aria-hidden="true">·</span>
                <span>{{ sourceName(row.original.income_source_id) }}</span>
              </template>
            </div>
            <p v-if="row.original.description" class="row-card-note">
              {{ row.original.description }}
            </p>
          </div>
          <div class="row-card-actions">
            <EditDeleteActions
              :item-name="entryName(row.original)"
              :deleting="row.original.id === removingId"
              @edit="openEdit(row.original)"
              @confirm="crudRemove(row.original.id)"
            />
          </div>
        </li>
      </template>

      <template #body="{ rows }">
        <tr
          v-for="(row, index) in rows"
          :key="row.original.id"
          class="table-row"
          :style="{ '--i': String(Math.min(index, 15)) }"
          :class="{ removing: row.original.id === removingId, 'row-new': row.original.id === newId }"
        >
          <td class="col-date">{{ fmtDate(row.original.date) }}</td>
          <td class="col-num amount-positive">{{ txAmount(row.original) }}</td>
          <td>
            <span v-if="row.original.income_source_id" class="source-pill">{{ sourceName(row.original.income_source_id) }}</span>
            <span v-else class="muted">—</span>
          </td>
          <td><span class="account-pill">{{ refs.storageAccountLabelById(row.original.storage_account_id) }}</span></td>
          <td v-if="hasDescriptions" class="col-desc">{{ row.original.description || '' }}</td>
          <td class="col-actions">
            <EditDeleteActions
              :item-name="entryName(row.original)"
              :deleting="row.original.id === removingId"
              @edit="openEdit(row.original)"
              @confirm="crudRemove(row.original.id)"
            />
          </td>
        </tr>
      </template>
    </BaseDataTable>
  </div>

  <div ref="sentinel" class="scroll-sentinel" />
  <p v-if="loading && items.length" class="text-muted load-more">Loading more...</p>

  <BaseModal
    :show="showModal"
    :submitting="saving"
    :dirty="dirty"
    :submit-error="saveError"
    :submit-label="editing ? 'Save changes' : 'Add income'"
    :title="`${editing ? 'Edit' : 'New'} Income`"
    @close="showModal = false"
    @submit="save"
  >
    <RecentIncomeShortcuts
      v-if="!editing"
      :account-id="queryFilters.storage_account_id"
      :source-id="queryFilters.income_source_id"
      @select="useIncomePair"
    />
    <div class="form-group">
      <label for="income-amount">{{ amountFieldLabel }}</label>
      <input
        id="income-amount"
        ref="amountInput"
        v-model.number="form.amount"
        data-initial-focus
        type="number"
        step="0.00000001"
        min="0.00000001"
        required
        :class="{ 'input-invalid': formErrors.amount && touchedFields.has('amount') }"
        :aria-invalid="!!formErrors.amount && touchedFields.has('amount')"
        :aria-describedby="formErrors.amount && touchedFields.has('amount') ? 'income-amount-error' : undefined"
        @blur="touchedFields = new Set([...touchedFields, 'amount'])"
      />
      <button
        v-if="!editing && suggestedAmount !== null && form.amount !== suggestedAmount"
        type="button"
        class="last-amount-pill"
        @click="applySuggestedAmount"
      >
        Use last amount: <strong class="num">{{ fmtMoney(suggestedAmount, refs.currencyById(form.currency_id)?.code) }}</strong>
      </button>
      <p v-if="formErrors.amount && touchedFields.has('amount')" id="income-amount-error" class="field-error">
        {{ formErrors.amount }}
      </p>
    </div>
    <div class="form-group">
      <label for="income-account">Account</label>
      <select id="income-account" v-model.number="form.storage_account_id" required @change="onAccountChange">
        <option v-for="acc in accountOptions" :key="acc.id" :value="acc.id">
          {{ acc.label }}
        </option>
      </select>
    </div>
    <div class="form-group">
      <label for="income-date">Date</label>
      <input id="income-date" v-model="form.date" type="date" required />
    </div>
    <div class="form-group">
      <div class="source-label-row">
        <label for="income-source">Source (optional)</label>
        <button type="button" class="inline-source-toggle" @click="addingInlineSource = !addingInlineSource; inlineSourceError = ''">
          <PhPlus :size="12" weight="bold" aria-hidden="true" />
          {{ addingInlineSource ? 'Cancel' : 'New source' }}
        </button>
      </div>
      <div v-if="addingInlineSource" class="inline-source-form">
        <input
          v-model="inlineSourceName"
          type="text"
          maxlength="100"
          class="form-input-sm"
          placeholder="e.g. Salary, Freelance"
          aria-label="New income source name"
          @keydown.enter.prevent="createInlineSource"
        />
        <BaseButton size="sm" variant="primary" :disabled="!inlineSourceName.trim()" :loading="inlineSourceSaving" @click="createInlineSource">Add</BaseButton>
      </div>
      <p v-if="inlineSourceError" class="field-error" role="alert">{{ inlineSourceError }}</p>
      <select v-if="incomeSources.length" id="income-source" v-model.number="form.income_source_id">
        <option :value="null">No source</option>
        <option v-for="src in incomeSources" :key="src.id" :value="src.id">{{ src.name }}</option>
      </select>
      <p v-else-if="!addingInlineSource" class="muted inline-source-empty">No income sources yet. Click New source to tag this payment.</p>
    </div>
    <details class="form-group income-note" :open="Boolean(editing?.description)">
      <summary>Note (optional)</summary>
      <input id="income-description" v-model="form.description" aria-label="Note" type="text" maxlength="500" />
    </details>
  </BaseModal>

  <QuickSetupModal :show="showQuickSetup" @close="showQuickSetup = false" @done="reload" />
</template>

<style scoped>
.income-note summary { width: fit-content; color: var(--ink-2); cursor: pointer; }
.income-note input { margin-top: 6px; }
.last-amount-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  margin-top: 6px;
  padding: 4px 10px;
  border-radius: var(--r-pill);
  background: var(--glass-accent);
  color: var(--accent-ink);
  font-size: 12px;
}
.source-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}
.source-label-row label {
  margin-bottom: 0;
}
.inline-source-toggle {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--accent-ink);
}
.inline-source-form {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
}
.inline-source-form input {
  flex: 1;
  min-width: 0;
}
.inline-source-empty {
  margin: 0;
  font-size: 12.5px;
}

.filter-field {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.filter-select {
  max-width: 180px;
}

.col-actions {
  white-space: nowrap;
  text-align: right;
}

.col-date {
  white-space: nowrap;
}

.col-desc {
  max-width: 320px;
  overflow-wrap: anywhere;
}

.scroll-sentinel {
  height: 1px;
}

.load-more {
  text-align: center;
  padding: 1rem;
}

@media (max-width: 640px) {
  .filter-field {
    flex: 1 1 100%;
    min-width: 0;
  }

  .filter-select {
    flex: 1;
    min-width: 0;
    max-width: none;
  }
}
</style>
