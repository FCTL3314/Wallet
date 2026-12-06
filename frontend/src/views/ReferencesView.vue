<script setup lang="ts">
import { ref, computed, watch, nextTick, onBeforeUnmount, useTemplateRef } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useReferencesStore } from '../stores/references'
import { usePreferredCurrency } from '../composables/useConversionTarget'
import { useNotificationsStore } from '../stores/notifications'
import { getErrorMessage } from '../api/errors'
import { PhCheckCircle, PhSparkle } from '@phosphor-icons/vue'
import QuickSetupModal from '../components/QuickSetupModal.vue'
import {
  currenciesApi, storageLocationsApi, storageAccountsApi, incomeSourcesApi,
  type Currency, type StorageLocation, type IncomeSource, type CatalogCurrency,
  type RateInfo, type StorageAccount,
} from '../api/references'
import { fmtDate, fmtRate, localDateStr, parseDate } from '../utils/format'
import { useAsync } from '../composables/useAsync'
import { useCrudSection } from '../composables/useCrudSection'
import BaseButton from '../components/BaseButton.vue'
import BaseCard from '../components/BaseCard.vue'
import BaseConfirmButton from '../components/BaseConfirmButton.vue'
import BaseModal from '../components/BaseModal.vue'
import EditDeleteActions from '../components/EditDeleteActions.vue'
import SettingsSection from '../components/SettingsSection.vue'

type ReferencesTab = 'currencies' | 'locations' | 'accounts' | 'income'

const REF_TABS: { id: ReferencesTab; label: string }[] = [
  { id: 'currencies', label: 'Currencies' },
  { id: 'locations',  label: 'Locations' },
  { id: 'accounts',   label: 'Accounts' },
  { id: 'income',     label: 'Income sources' },
]
const DEFAULT_TAB: ReferencesTab = 'currencies'
const SYSTEM_RATE_CURRENCY = 'USD'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const refs = useReferencesStore()
const notifications = useNotificationsStore()
const fetchAll = () => refs.fetchAll()

const showQuickSetup = ref(false)
const baseCurrencySaving = ref(false)
const baseCurrencyCode = usePreferredCurrency()

async function changeBaseCurrency(event: Event) {
  const select = event.target as HTMLSelectElement
  const code = select.value
  if (!code || baseCurrencySaving.value || code === baseCurrencyCode.value) return
  baseCurrencySaving.value = true
  try {
    await auth.updateBaseCurrency(code)
    notifications.add({ type: 'success', title: 'Base currency updated', message: `Report totals now default to ${code}.` })
  } catch (error) {
    notifications.add({ type: 'error', title: 'Could not update base currency', message: getErrorMessage(error) })
    select.value = baseCurrencyCode.value
  } finally {
    baseCurrencySaving.value = false
  }
}

function isReferencesTab(value: unknown): value is ReferencesTab {
  return REF_TABS.some((tab) => tab.id === value)
}

const activeTab = computed<ReferencesTab>({
  get: () => (isReferencesTab(route.query.tab) ? route.query.tab : DEFAULT_TAB),
  set: (value) => {
    router.replace({ query: { ...route.query, tab: value } })
  },
})

const locationCrud = useCrudSection(storageLocationsApi, fetchAll, { entityName: 'Location' })
const accountCrud = useCrudSection(storageAccountsApi, fetchAll, { entityName: 'Account' })
const sourceCrud = useCrudSection(incomeSourcesApi, fetchAll, { entityName: 'Income source' })
const pendingTracking = ref(new Set<number>())

async function toggleTracking(account: StorageAccount) {
  if (pendingTracking.value.has(account.id)) return
  pendingTracking.value.add(account.id)
  try {
    const { data } = await storageAccountsApi.update(account.id, { track_balance: !account.track_balance })
    refs.storageAccounts = refs.storageAccounts.map(item => item.id === account.id ? data : item)
  } catch (error) {
    notifications.add({ type: 'error', title: 'Could not change account tracking', message: getErrorMessage(error) })
  } finally {
    pendingTracking.value.delete(account.id)
  }
}

const needsCurrency = computed(() => !refs.currencies.length)
const needsLocation = computed(() => !refs.storageLocations.length)
const accountSetupReady = computed(() => !needsCurrency.value && !needsLocation.value)
const setupLink = computed(() => {
  if (activeTab.value === 'accounts' && refs.storageAccounts.some(account => account.track_balance)) {
    return { to: '/balance-snapshots?create=1', label: 'Reconcile balances' }
  }
  if (activeTab.value === 'income' && refs.incomeSources.length && refs.storageAccounts.length) {
    return { to: '/transactions?create=1', label: 'Record income' }
  }
  if (refs.storageAccounts.length || (activeTab.value === 'income' && !refs.incomeSources.length)) return null
  if (needsCurrency.value) return activeTab.value === 'currencies' ? null : { to: '/references?tab=currencies', label: 'Add a currency' }
  if (needsLocation.value) return activeTab.value === 'locations' ? null : { to: '/references?tab=locations', label: 'Add a location' }
  return activeTab.value === 'accounts' ? null : { to: '/references?tab=accounts', label: 'Create an account' }
})

function warnIncomplete(message: string) {
  notifications.add({ type: 'warning', title: 'Nothing to add', message })
}

const addMode = ref<'catalog' | 'custom'>('catalog')

const catalogSearch = ref('')
const selectedCatalog = ref<CatalogCurrency | null>(null)

const showCatalogDropdown = ref(false)
const catalogInput = useTemplateRef<HTMLInputElement>('catalogInput')
const catalogResults = useTemplateRef<HTMLElement>('catalogResults')
const customCodeInput = useTemplateRef<HTMLInputElement>('customCodeInput')

let catalogDebounce: ReturnType<typeof setTimeout> | null = null

const {data: catalog, loading: catalogLoading, error: catalogError, execute: fetchCatalog} = useAsync(async () => {
  const search = catalogSearch.value.trim()
  const { data } = await currenciesApi.catalog(search ? { search, limit: 20 } : { limit: 50 })
  return search === catalogSearch.value.trim() ? data : []
})
const filteredCatalog = computed(() => (catalog.value ?? []).filter(item => !refs.currencyByCode(item.code)))
const catalogMessage = computed(() => {
  if (catalogError.value) return 'Currency catalog unavailable.'
  if (catalogLoading.value || !catalog.value) return 'Searching…'
  if (filteredCatalog.value.length) return ''
  return catalogSearch.value.trim() ? 'No matching currencies to add.' : 'Search by code or name for another currency.'
})

watch(catalogSearch, () => {
  if (catalogDebounce) clearTimeout(catalogDebounce)
  catalog.value = null
  if (!selectedCatalog.value) catalogDebounce = setTimeout(fetchCatalog, 200)
})

onBeforeUnmount(() => {
  if (catalogDebounce) clearTimeout(catalogDebounce)
})

function onCatalogInputFocus() {
  if (selectedCatalog.value) return
  showCatalogDropdown.value = true
  if (!catalog.value && !catalogLoading.value) fetchCatalog()
}

function onCatalogInput() {
  selectedCatalog.value = null
  showCatalogDropdown.value = true
}

function chooseCatalogMatch(event: KeyboardEvent) {
  if (!showCatalogDropdown.value || selectedCatalog.value) return
  event.preventDefault()
  const [match] = filteredCatalog.value
  if (match && filteredCatalog.value.length === 1) selectCatalogItem(match)
  else catalogResults.value?.querySelector('button')?.focus()
}

function closeCatalogDropdown() {
  catalogInput.value?.focus()
  showCatalogDropdown.value = false
}

function onCatalogFocusOut(event: FocusEvent) {
  if (!(event.currentTarget as HTMLElement).contains(event.relatedTarget as Node | null)) {
    showCatalogDropdown.value = false
  }
}

function selectCatalogItem(item: CatalogCurrency) {
  selectedCatalog.value = item
  catalogSearch.value = `${item.code} — ${item.name}`
  showCatalogDropdown.value = false
}

const newCustom = ref({ code: '', symbol: '', name: '' })
const existingCustomCode = computed(() => refs.currencyByCode(newCustom.value.code.trim().toUpperCase()))

const canAddCurrency = computed(() =>
  addMode.value === 'catalog'
    ? selectedCatalog.value !== null
    : Boolean(newCustom.value.code.trim() && newCustom.value.symbol.trim() && !existingCustomCode.value)
)

async function switchToCustom() {
  addMode.value = 'custom'
  selectedCatalog.value = null
  catalogSearch.value = ''
  showCatalogDropdown.value = false
  await nextTick()
  customCodeInput.value?.focus()
}

async function switchToCatalog() {
  addMode.value = 'catalog'
  newCustom.value = { code: '', symbol: '', name: '' }
  await nextTick()
  catalogInput.value?.focus()
}

async function addRateCurrency() {
  closeManualRatesModal()
  await router.replace({ path: '/references', query: { tab: 'currencies' } })
  await switchToCatalog()
}

const currencySaving = ref(false)

async function addCurrency() {
  if (currencySaving.value) return
  if (!canAddCurrency.value) {
    warnIncomplete(
      addMode.value === 'catalog'
        ? 'Pick a currency from the catalog first.'
        : 'Enter a currency code and symbol first.'
    )
    return
  }
  currencySaving.value = true
  try {
    if (addMode.value === 'catalog' && selectedCatalog.value) {
      await currenciesApi.create({ catalog_id: selectedCatalog.value.id })
      selectedCatalog.value = null
      catalogSearch.value = ''
    } else {
      await currenciesApi.create({
        code: newCustom.value.code.trim(),
        symbol: newCustom.value.symbol.trim(),
        name: newCustom.value.name.trim() || undefined,
      })
      newCustom.value = { code: '', symbol: '', name: '' }
    }
    await refs.fetchAll()
  } finally {
    currencySaving.value = false
  }
}

const deleteCurrency = async (id: number) => {
  await currenciesApi.delete(id)
  await refs.fetchAll()
}

const editingCurrency = ref<Currency | null>(null)
const editCurrencyForm = ref({ code: '', symbol: '', name: '' })

function openEditCurrency(c: Currency) {
  editingCurrency.value = c
  editCurrencyForm.value = { code: c.code, symbol: c.symbol, name: c.name ?? '' }
}

const currencyChanges = computed(() => {
  const item = editingCurrency.value
  const changes: Partial<Pick<Currency, 'code' | 'symbol' | 'name'>> = {}
  if (!item) return changes
  const code = editCurrencyForm.value.code.trim().toUpperCase()
  const symbol = editCurrencyForm.value.symbol.trim()
  const name = editCurrencyForm.value.name.trim() || null
  if (code !== item.code) changes.code = code
  if (symbol !== item.symbol) changes.symbol = symbol
  if (item.is_custom && name !== item.name) changes.name = name
  return changes
})

const canSaveCurrency = computed(() =>
  !!editCurrencyForm.value.code.trim() && !!editCurrencyForm.value.symbol.trim() && Object.keys(currencyChanges.value).length > 0
)

async function saveEditCurrency() {
  if (!editingCurrency.value || !canSaveCurrency.value || currencySaving.value) return
  currencySaving.value = true
  try {
    await currenciesApi.update(editingCurrency.value.id, currencyChanges.value)
    editingCurrency.value = null
    await refs.fetchAll()
  } finally {
    currencySaving.value = false
  }
}

const { data: rates, execute: loadAllRates } = useAsync(async () => {
  if (!baseCurrencyCode.value) return {}
  return (await currenciesApi.ratesAll(baseCurrencyCode.value)).data
})
const rateInfoMap = computed(() => rates.value ?? {})
watch([baseCurrencyCode, () => refs.currencies], loadAllRates, { immediate: true })

const manualRateModalCurrency = ref<Currency | null>(null)
const { data: manualRates, loading: manualRatesLoading, error: manualRatesError, execute: loadManualRates } = useAsync(async () => {
  const currency = manualRateModalCurrency.value
  return currency ? (await currenciesApi.getManualRates(currency.id)).data : []
})
const manualRateSaving = ref(false)
const manualRateError = ref('')

const quoteDate = computed(() => {
  const date = route.query.quoteDate
  if (typeof date !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(date)) return ''
  return localDateStr(parseDate(date)) === date ? date : ''
})

function emptyManualRateForm(toCode: string, historicalDate = '') {
  return {
    to_code: toCode,
    rate: null as number | null,
    valid_from: historicalDate || localDateStr(),
    valid_to: historicalDate,
  }
}

const manualRateForm = ref(emptyManualRateForm(''))

const manualRateTargets = computed(() =>
  refs.currencies.filter((c) => c.id !== manualRateModalCurrency.value?.id)
)

watch(manualRateForm, () => { manualRateError.value = '' }, { deep: true })

async function openManualRatesModal(c: Currency, requestedTarget?: string, historicalDate = '') {
  manualRateModalCurrency.value = c
  const target = manualRateTargets.value.find(target => target.code === requestedTarget)
    ?? manualRateTargets.value.find(target => target.code === baseCurrencyCode.value)
  manualRateForm.value = emptyManualRateForm(target?.code ?? manualRateTargets.value[0]?.code ?? '', historicalDate)
  manualRateError.value = ''
  showRateHistory.value = false
  rateHistory.value = null
  await loadManualRates()
}

function validateManualRate(): string {
  const form = manualRateForm.value
  if (!manualRateTargets.value.some(target => target.code === form.to_code)) return 'Choose the currency to convert to.'
  const rateVal = Number(form.rate)
  if (!Number.isFinite(rateVal) || rateVal <= 0) {
    return 'Enter a rate greater than zero.'
  }
  if (!form.valid_from) return 'Choose the date this rate starts from.'
  if (form.valid_to && form.valid_to < form.valid_from) {
    return '"Valid to" cannot be earlier than "Valid from".'
  }
  return ''
}

async function saveManualRate() {
  const currency = manualRateModalCurrency.value
  if (!currency || manualRateSaving.value) return

  const validationError = validateManualRate()
  if (validationError) {
    manualRateError.value = validationError
    return
  }

  manualRateSaving.value = true
  try {
    await currenciesApi.createManualRate(currency.id, {
      to_code: manualRateForm.value.to_code,
      rate: Number(manualRateForm.value.rate),
      valid_from: manualRateForm.value.valid_from,
      valid_to: manualRateForm.value.valid_to || null,
    })
  } catch {
    manualRateError.value = 'Could not save the rate. Please check the values and try again.'
    return
  } finally {
    manualRateSaving.value = false
  }

  manualRateForm.value = emptyManualRateForm(manualRateForm.value.to_code, quoteDate.value)
  manualRateError.value = ''
  await Promise.all([loadManualRates(), loadAllRates()])
}

async function deleteManualRate(rateId: number) {
  const currency = manualRateModalCurrency.value
  if (!currency) return
  await currenciesApi.deleteManualRate(currency.id, rateId)
  if (manualRateModalCurrency.value?.id === currency.id) await loadManualRates()
  await loadAllRates()
}

const { data: rateHistory, loading: rateHistoryLoading, error: rateHistoryError, execute: loadRateHistory } = useAsync<RateInfo[]>(async () => {
  const currency = manualRateModalCurrency.value
  return currency ? (await currenciesApi.rateHistory(currency.id, 30)).data : []
})
const showRateHistory = ref(false)

function toggleRateHistory() {
  showRateHistory.value = !showRateHistory.value
  if (showRateHistory.value) loadRateHistory()
}

watch([() => route.query.openRates, () => route.query.to, quoteDate, () => refs.currencies], ([id, to, date], previous) => {
  const currency = refs.currencyById(Number(id))
  if (currency && (manualRateModalCurrency.value?.id !== currency.id || to !== previous[1] || date !== previous[2])) {
    openManualRatesModal(currency, typeof to === 'string' ? to : undefined, date)
  }
}, { immediate: true })

function closeManualRatesModal() {
  manualRateModalCurrency.value = null
  manualRates.value = null
  rateHistory.value = null
  showRateHistory.value = false
  manualRateError.value = ''
  if (route.query.openRates !== undefined) {
    const query = { ...route.query }
    delete query.openRates
    delete query.to
    delete query.quoteDate
    router.replace({ query })
  }
}

const newLocation = ref('')
const canAddLocation = computed(() => Boolean(newLocation.value.trim()))

async function addLocation() {
  if (!canAddLocation.value) {
    warnIncomplete('Enter a location name first.')
    return
  }
  await locationCrud.add({ name: newLocation.value.trim() })
  newLocation.value = ''
}
const deleteLocation = (id: number) => locationCrud.remove(id)
const editingLocation = ref<StorageLocation | null>(null)
const editLocationForm = ref({ name: '' })
function openEditLocation(l: StorageLocation) {
  editingLocation.value = l
  editLocationForm.value = { name: l.name }
}
async function saveEditLocation() {
  if (!editingLocation.value) return
  await storageLocationsApi.update(editingLocation.value.id, editLocationForm.value)
  editingLocation.value = null
  await refs.fetchAll()
}

const newAccount = ref({ storage_location_id: 0, currency_id: 0 })
watch(() => refs.storageLocations, locations => {
  if (!locations.some(location => location.id === newAccount.value.storage_location_id)) {
    newAccount.value.storage_location_id = locations.length === 1 ? locations[0]!.id : 0
  }
}, { immediate: true })
const availableAccountCurrencies = computed(() => {
  const locationId = newAccount.value.storage_location_id
  const tracked = new Set(refs.storageAccounts.filter(account => account.storage_location_id === locationId).map(account => account.currency_id))
  return refs.currencies.filter(currency => !tracked.has(currency.id))
})
watch(availableAccountCurrencies, currencies => {
  if (!currencies.some(currency => currency.id === newAccount.value.currency_id)) {
    newAccount.value.currency_id = currencies.length === 1 ? currencies[0]!.id : 0
  }
}, { immediate: true })
const canAddAccount = computed(() => !!newAccount.value.storage_location_id && !!newAccount.value.currency_id)
const accountHint = computed(() => {
  if (!accountSetupReady.value) return 'Each account needs a currency and a location, such as a bank or cash wallet.'
  if (!availableAccountCurrencies.value.length) return 'This location already has an account in every currency you track.'
  return 'Choose a location and currency to add an account.'
})

async function addAccount() {
  if (!canAddAccount.value) {
    warnIncomplete('Pick both a storage location and a currency first.')
    return
  }
  await accountCrud.add({ ...newAccount.value })
}
const deleteAccount = (id: number) => accountCrud.remove(id)

const newSource = ref('')
const canAddSource = computed(() => Boolean(newSource.value.trim()))

async function addSource() {
  if (!canAddSource.value) {
    warnIncomplete('Enter an income source name first.')
    return
  }
  await sourceCrud.add({ name: newSource.value.trim() })
  newSource.value = ''
}
const deleteSource = (id: number) => sourceCrud.remove(id)

const editingSource = ref<IncomeSource | null>(null)
const editSourceForm = ref({ name: '' })
function openEditSource(s: IncomeSource) {
  editingSource.value = s
  editSourceForm.value = { name: s.name }
}
async function saveEditSource() {
  if (!editingSource.value) return
  await incomeSourcesApi.update(editingSource.value.id, editSourceForm.value)
  editingSource.value = null
  await refs.fetchAll()
}
</script>

<template>
  <div class="sections">
  <BaseCard v-if="refs.loaded && !refs.storageAccounts.length" class="setup-banner">
    <div class="setup-banner-row">
      <div class="setup-banner-copy">
        <div class="setup-steps" aria-label="Account setup steps">
          <button type="button" class="setup-step" :class="{ 'setup-step--done': !needsCurrency, 'setup-step--active': activeTab === 'currencies' }" @click="activeTab = 'currencies'">
            <PhCheckCircle v-if="!needsCurrency" :size="14" weight="fill" aria-hidden="true" />
            <span v-else class="setup-num">1</span>
            Currency
          </button>
          <span class="muted" aria-hidden="true">→</span>
          <button type="button" class="setup-step" :class="{ 'setup-step--done': !needsLocation, 'setup-step--active': activeTab === 'locations' }" @click="activeTab = 'locations'">
            <PhCheckCircle v-if="!needsLocation" :size="14" weight="fill" aria-hidden="true" />
            <span v-else class="setup-num">2</span>
            Bank / wallet
          </button>
          <span class="muted" aria-hidden="true">→</span>
          <button type="button" class="setup-step" :class="{ 'setup-step--active': activeTab === 'accounts' }" @click="activeTab = 'accounts'">
            <span class="setup-num">3</span>
            Account
          </button>
        </div>
        <p class="muted setup-banner-sub">Prefer the fast path? Create your currency, bank or wallet and first account together.</p>
      </div>
      <button type="button" class="btn btn--primary btn--sm" @click="showQuickSetup = true">
        <PhSparkle :size="15" weight="duotone" aria-hidden="true" />
        Quick setup (1 step)
      </button>
    </div>
  </BaseCard>

  <BaseCard class="ref-tabs-card">
    <div class="segmented ref-tabs" role="group" aria-label="Account and currency settings">
      <button
        v-for="t in REF_TABS"
        :key="t.id"
        type="button"
        :class="{ on: activeTab === t.id }"
        :aria-current="activeTab === t.id ? 'page' : undefined"
        @click="activeTab = t.id"
      >{{ t.label }}</button>
    </div>
  </BaseCard>

  <BaseCard v-if="refs.error" role="alert">
    <div class="row-between"><span>{{ refs.error }}</span><BaseButton size="sm" @click="fetchAll">Retry</BaseButton></div>
  </BaseCard>
  <BaseCard v-else-if="!refs.loaded" role="status">Loading accounts and currencies…</BaseCard>
  <div v-else class="ref-pane">

    <BaseCard v-if="activeTab === 'currencies'" data-onboarding="currencies-section" title="Currencies">
      <div class="base-currency-row">
        <div class="base-currency-meta">
          <label class="base-currency-label" for="ref-base-currency">Base currency</label>
          <span class="muted base-currency-hint">Used to combine totals in Dashboard, Analytics and Budget.</span>
        </div>
        <select
          v-if="refs.currencies.length"
          id="ref-base-currency"
          class="form-input-sm base-currency-select"
          :value="baseCurrencyCode"
          :disabled="baseCurrencySaving"
          @change="changeBaseCurrency"
        >
          <option v-for="c in refs.currencies" :key="c.code" :value="c.code">
            {{ c.code }}<template v-if="c.name"> — {{ c.name }}</template>
          </option>
        </select>
        <span v-else class="base-currency-value muted">Add a currency below</span>
      </div>

      <form class="settings-item-row" @submit.prevent="addCurrency">
        <template v-if="addMode === 'catalog'">
          <div class="catalog-autocomplete" @focusout="onCatalogFocusOut" @keydown.esc="closeCatalogDropdown">
            <input
              ref="catalogInput"
              v-model="catalogSearch"
              class="form-input-sm"
              placeholder="Search currency (e.g. USD, Euro)"
              :aria-busy="catalogLoading"
              aria-label="Search currencies"
              @focus="onCatalogInputFocus"
              @input="onCatalogInput"
              @keydown.enter="chooseCatalogMatch"
              @keydown.down.prevent="catalogResults?.querySelector('button')?.focus()"
            />
            <div v-if="showCatalogDropdown" ref="catalogResults" class="autocomplete">
              <p v-if="catalogMessage" role="status" class="catalog-message">{{ catalogMessage }}</p>
              <button v-if="catalogError" type="button" class="autocomplete-item" @click="fetchCatalog">Retry search</button>
              <button v-if="catalogMessage && !catalogLoading && (catalog || catalogError)" type="button" class="autocomplete-item" @click="switchToCustom">Add custom currency</button>
              <button
                v-for="item in filteredCatalog"
                :key="item.id"
                type="button"
                class="autocomplete-item"
                @click="selectCatalogItem(item)"
              >
                <span class="catalog-item-code">{{ item.code }}</span>
                <span class="catalog-item-name">{{ item.name }}</span>
                <span class="currency-type-badge" :class="`currency-type-badge--${item.currency_type}`">
                  {{ item.currency_type }}
                </span>
                <span v-if="item.has_rates" class="currency-type-badge currency-type-badge--catalog">auto rates</span>
              </button>
            </div>
          </div>
          <BaseButton type="submit" variant="primary" size="sm" :disabled="!canAddCurrency" :loading="currencySaving">Add currency</BaseButton>
        </template>
        <template v-else>
          <input ref="customCodeInput" v-model="newCustom.code" aria-label="Currency code" :aria-invalid="!!existingCustomCode" :aria-describedby="existingCustomCode ? 'existing-currency-hint' : undefined" maxlength="10" placeholder="Code (USD)" class="form-input-sm input-grow" />
          <input v-model="newCustom.symbol" aria-label="Currency symbol" maxlength="5" placeholder="Symbol ($)" class="form-input-sm input-symbol" />
          <input v-model="newCustom.name" aria-label="Currency name" maxlength="100" placeholder="Name (optional)" class="form-input-sm input-grow" />
          <BaseButton type="submit" variant="primary" size="sm" :disabled="!canAddCurrency" :loading="currencySaving">Add currency</BaseButton>
        </template>
      </form>
      <p v-if="addMode === 'custom' && existingCustomCode" id="existing-currency-hint" class="field-error">{{ existingCustomCode.code }} is already in your currencies.</p>

      <div class="add-mode-toggle">
        <button v-if="addMode === 'catalog'" type="button" class="mode-link" @click="switchToCustom">
          Add custom currency instead
        </button>
        <button v-else type="button" class="mode-link" @click="switchToCatalog">
          Search catalog instead
        </button>
      </div>

      <TransitionGroup tag="div" name="settings-item">
        <div v-for="c in refs.currencies" :key="c.id" class="settings-item">
          <template v-if="editingCurrency?.id === c.id">
            <div class="edit-fields">
              <input v-model="editCurrencyForm.code" maxlength="10" class="form-input-sm input-code" aria-label="Currency code" />
              <input v-model="editCurrencyForm.symbol" maxlength="5" class="form-input-sm input-symbol-sm" aria-label="Currency symbol" />
              <input v-if="c.is_custom" v-model="editCurrencyForm.name" maxlength="100" placeholder="Name (optional)" class="form-input-sm input-grow" aria-label="Currency name" />
            </div>
            <div class="inline-actions">
              <BaseButton variant="primary" size="sm" :disabled="!canSaveCurrency" :loading="currencySaving" @click="saveEditCurrency">Save</BaseButton>
              <BaseButton variant="secondary" size="sm" @click="editingCurrency = null">Cancel</BaseButton>
            </div>
          </template>
          <template v-else>
            <div class="currency-item-info">
              <div class="currency-item-main">
                <span class="currency-item-code">{{ c.code }}</span>
                <span v-if="c.symbol && c.symbol !== c.code" class="currency-item-symbol">({{ c.symbol }})</span>
                <span v-if="c.name" class="currency-item-name">{{ c.name }}</span>
                <span class="currency-type-badge" :class="c.is_custom ? 'currency-type-badge--custom' : 'currency-type-badge--catalog'">
                  {{ c.is_custom ? 'Custom' : 'Catalog' }}
                </span>
              </div>
              <span
                v-if="rateInfoMap[c.id]?.rate && c.code !== baseCurrencyCode"
                class="currency-rate-inline"
                :class="{ 'currency-rate-inline--stale': rateInfoMap[c.id]!.status === 'stale' }"
              >
                1 {{ c.code }} = {{ fmtRate(Number(rateInfoMap[c.id]!.rate)) }} {{ baseCurrencyCode }}
              </span>
              <span
                v-else-if="rateInfoMap[c.id]?.status === 'missing' && c.code !== baseCurrencyCode"
                class="currency-rate-inline currency-rate-inline--missing"
              >
                no rate
              </span>
            </div>
            <div class="currency-item-actions">
              <button
                type="button"
                class="btn btn--sm"
                :aria-label="`Manage exchange rates for ${c.code}`"
                title="Manage manual exchange rates"
                @click="openManualRatesModal(c)"
              >Exchange rates</button>
              <EditDeleteActions :item-name="c.code" @edit="openEditCurrency(c)" @confirm="deleteCurrency(c.id)" />
            </div>
          </template>
        </div>
      </TransitionGroup>
      <RouterLink v-if="setupLink" class="btn btn--sm setup-link" :to="setupLink.to">{{ setupLink.label }} <span aria-hidden="true">→</span></RouterLink>
    </BaseCard>

    <SettingsSection
      v-if="activeTab === 'locations'"
      data-onboarding="storage-locations-section"
      title="Locations"
      add-label="Add location"
      :add-loading="locationCrud.adding.value"
      :next-action="setupLink"
      :items="refs.storageLocations"
      :add-disabled="!canAddLocation"
      add-hint="Where do you keep money? Add your bank, cash wallet or brokerage."
      @add="addLocation"
    >
      <template #add-form>
        <input v-model="newLocation" placeholder="e.g. Cash wallet" class="form-input-sm input-grow" aria-label="Location name" />
      </template>
      <template #default="{ item: l }">
        <template v-if="editingLocation?.id === l.id">
          <input v-model="editLocationForm.name" class="form-input-sm input-grow" aria-label="Storage location name" />
          <div class="inline-actions">
            <BaseButton variant="primary" size="sm" @click="saveEditLocation">Save</BaseButton>
            <BaseButton variant="secondary" size="sm" @click="editingLocation = null">Cancel</BaseButton>
          </div>
        </template>
        <template v-else>
          <span>{{ l.name }}</span>
          <EditDeleteActions :item-name="l.name" @edit="openEditLocation(l)" @confirm="deleteLocation(l.id)" />
        </template>
      </template>
    </SettingsSection>

    <SettingsSection
      v-if="activeTab === 'accounts'"
      data-onboarding="storage-accounts-section"
      title="Accounts"
      add-label="Add account"
      :add-loading="accountCrud.adding.value"
      :next-action="setupLink"
      :items="refs.storageAccounts"
      :add-disabled="!canAddAccount"
      :add-hint="accountHint"
      @add="addAccount"
    >
      <template v-if="accountSetupReady" #add-form>
        <select v-model.number="newAccount.storage_location_id" class="form-input-sm input-grow" aria-label="Storage location">
          <option :value="0" disabled>Location</option>
          <option v-for="l in refs.storageLocations" :key="l.id" :value="l.id">{{ l.name }}</option>
        </select>
        <select v-model.number="newAccount.currency_id" class="form-input-sm input-grow" aria-label="Currency">
          <option :value="0" disabled>Currency</option>
          <option v-for="c in availableAccountCurrencies" :key="c.id" :value="c.id">{{ c.code }}</option>
        </select>
      </template>
      <template #default="{ item: a }">
        <div class="account-tracking">
          <div class="account-tracking-info">
            <span class="account-tracking-name">{{ refs.storageAccountLabel(a) }}</span>
            <small class="muted">{{ a.track_balance ? 'Included in balance checks' : 'Income only — excluded from balance checks' }}</small>
          </div>
          <label class="account-switch-wrap">
            <span class="account-switch-label">{{ a.track_balance ? 'Track balances' : 'Income only' }}</span>
            <span class="switch">
              <input
                type="checkbox"
                :checked="a.track_balance"
                :aria-label="`Include ${refs.storageAccountLabel(a)} in balance checks`"
                :disabled="pendingTracking.has(a.id)"
                @change="toggleTracking(a)"
              />
              <span />
            </span>
          </label>
        </div>
        <BaseConfirmButton :item-name="refs.storageAccountLabel(a)" @confirm="deleteAccount(a.id)" />
      </template>
    </SettingsSection>

    <SettingsSection
      v-if="activeTab === 'income'"
      data-onboarding="income-sources-section"
      title="Income sources"
      add-label="Add source"
      :add-loading="sourceCrud.adding.value"
      :next-action="setupLink"
      :items="refs.incomeSources"
      :add-disabled="!canAddSource"
      add-hint="Group income by where it comes from, such as a salary, freelance work or dividends."
      @add="addSource"
    >
      <template #add-form>
        <input v-model="newSource" placeholder="e.g. Salary" class="form-input-sm input-grow" aria-label="Income source name" />
      </template>
      <template #default="{ item: s }">
        <template v-if="editingSource?.id === s.id">
          <input v-model="editSourceForm.name" class="form-input-sm input-grow" aria-label="Income source name" />
          <div class="inline-actions">
            <BaseButton variant="primary" size="sm" @click="saveEditSource">Save</BaseButton>
            <BaseButton variant="secondary" size="sm" @click="editingSource = null">Cancel</BaseButton>
          </div>
        </template>
        <template v-else>
          <span>{{ s.name }}</span>
          <EditDeleteActions :item-name="s.name" @edit="openEditSource(s)" @confirm="deleteSource(s.id)" />
        </template>
      </template>
    </SettingsSection>

  </div>
  </div>

  <BaseModal
    :show="!!manualRateModalCurrency"
    :title="`Manual Exchange Rates — ${manualRateModalCurrency?.code ?? ''}`"
    :submitting="manualRateSaving"
    :submit-disabled="!manualRateTargets.length"
    submit-label="Add rate"
    cancel-label="Close"
    @close="closeManualRatesModal"
    @submit="saveManualRate"
  >
    <div v-if="manualRateTargets.length" class="manual-rate-form">
      <p v-if="quoteDate" class="catalog-message">This report needs a rate for {{ fmtDate(quoteDate) }}. Extend the dates if the same rate applies longer.</p>
      <div class="form-row">
        <div class="form-field">
          <label class="form-label" for="manual-rate-from">From</label>
          <input
            id="manual-rate-from"
            :value="manualRateModalCurrency?.code"
            class="form-input-sm"
            readonly
          />
        </div>
        <div class="form-field">
          <label class="form-label" for="manual-rate-to">To</label>
          <select id="manual-rate-to" v-model="manualRateForm.to_code" class="form-input-sm">
            <option v-for="c in manualRateTargets" :key="c.code" :value="c.code">
              {{ c.code }}<template v-if="c.name"> — {{ c.name }}</template>
            </option>
          </select>
        </div>
        <div class="form-field">
          <label class="form-label" for="manual-rate-value">{{ manualRateForm.to_code }} per 1 {{ manualRateModalCurrency?.code }}</label>
          <input
            id="manual-rate-value"
            v-model="manualRateForm.rate"
            type="number"
            step="any"
            min="0"
            class="form-input-sm"
            placeholder="1.00"
          />
        </div>
      </div>
      <div class="form-row">
        <div class="form-field">
          <label class="form-label" for="manual-rate-valid-from">Valid From</label>
          <input id="manual-rate-valid-from" v-model="manualRateForm.valid_from" type="date" class="form-input-sm" />
        </div>
        <div class="form-field">
          <label class="form-label" for="manual-rate-valid-to">Valid To (optional)</label>
          <input id="manual-rate-valid-to" v-model="manualRateForm.valid_to" :min="manualRateForm.valid_from" type="date" class="form-input-sm" />
        </div>
      </div>
      <p v-if="manualRateError" class="error-msg" role="alert">{{ manualRateError }}</p>
    </div>
    <div v-else class="manual-rate-form">
      <p class="muted">Add a second currency to set the exchange rate between them.</p>
      <BaseButton size="sm" @click="addRateCurrency">Add a currency</BaseButton>
    </div>

    <div v-if="manualRatesLoading" class="manual-rates-loading">Loading rates...</div>
    <p v-else-if="manualRatesError" class="field-error" role="alert">{{ manualRatesError }}</p>
    <div v-else-if="manualRates?.length" class="manual-rates-list">
      <div class="manual-rates-list-title">Existing rates</div>
      <div
        v-for="mr in manualRates"
        :key="mr.id"
        class="manual-rate-row"
      >
        <span class="manual-rate-pair">{{ mr.from_code }} → {{ mr.to_code }}</span>
        <span class="manual-rate-value">{{ fmtRate(Number(mr.rate)) }} {{ mr.to_code }}</span>
        <span class="manual-rate-dates">{{ mr.valid_from }}<template v-if="mr.valid_to"> – {{ mr.valid_to }}</template></span>
        <BaseConfirmButton :item-name="`${mr.from_code} → ${mr.to_code} rate from ${mr.valid_from}`" @confirm="deleteManualRate(mr.id)" />
      </div>
    </div>
    <div v-else class="manual-rates-empty">No manual rates yet.</div>

    <div class="rate-history-section">
      <button type="button" class="rate-history-toggle" :aria-expanded="showRateHistory" @click="toggleRateHistory">
        {{ showRateHistory ? 'Hide' : 'Show' }} system rate history (last 30 quotes)
      </button>
      <div v-if="showRateHistory" class="rate-history-list">
        <div v-if="rateHistoryLoading" class="manual-rates-loading">Loading history...</div>
        <p v-else-if="rateHistoryError" class="field-error" role="alert">{{ rateHistoryError }}</p>
        <template v-else-if="rateHistory?.length">
          <div class="rate-history-row" v-for="(entry, i) in rateHistory" :key="i">
            <span class="rate-history-date">{{ entry.valid_date }}</span>
            <span class="rate-history-value">
              {{ entry.rate ? `${fmtRate(Number(entry.rate))} ${SYSTEM_RATE_CURRENCY}` : '—' }}
            </span>
          </div>
        </template>
        <div v-else class="manual-rates-empty">No system rate history available.</div>
      </div>
    </div>
  </BaseModal>

  <QuickSetupModal :show="showQuickSetup" @close="showQuickSetup = false" />
</template>

<style scoped>
.setup-banner {
  background-image: var(--glass-hero-art), radial-gradient(ellipse at top right, var(--glass-accent), transparent 72%);
}
.setup-banner-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px 18px;
}
.setup-banner-copy { display: grid; gap: 6px; }
.setup-banner-sub { margin: 0; font-size: 13px; }
.setup-steps { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.setup-step {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: var(--r-pill);
  border: 1px solid var(--hairline);
  background: var(--glass-control);
  color: var(--ink-2);
  font-size: 12.5px;
  font-weight: 500;
}
.setup-step--active {
  border-color: var(--accent);
  color: var(--accent-ink);
  background: var(--glass-accent);
  font-weight: 600;
}
.setup-step--done {
  color: var(--income-ink);
  background: var(--glass-income);
  border-color: transparent;
}
.setup-num {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: var(--glass-panel);
  font-size: 10.5px;
  font-weight: 700;
  display: grid;
  place-items: center;
}
.base-currency-meta {
  display: grid;
  gap: 2px;
  flex: 1;
  min-width: 180px;
}
.base-currency-hint {
  font-size: 12px;
}
.base-currency-select {
  max-width: 260px;
}
.account-tracking {
  display: flex;
  flex: 1;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
  margin-right: 10px;
  min-width: 0;
}
.account-tracking-info {
  display: grid;
  gap: 2px;
  min-width: 0;
}
.account-tracking-name {
  font-weight: 600;
  color: var(--ink);
}
.account-tracking-info small {
  font-size: 12px;
}
.account-switch-wrap {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}
.account-switch-label {
  font-size: 12.5px;
  color: var(--ink-2);
  font-weight: 500;
}
.ref-tabs-card { padding: 14px 16px; }
.ref-tabs { flex-wrap: nowrap; overflow-x: auto; max-width: 100%; }
.ref-pane { display: flex; flex-direction: column; gap: var(--gap-section); }

.input-grow { flex: 1; min-width: 0; }
.input-symbol { width: 64px; flex-shrink: 0; }
.input-code { width: 80px; flex-shrink: 0; }
.input-symbol-sm { width: 60px; flex-shrink: 0; }

.edit-fields {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  flex: 1;
  min-width: 0;
}

.inline-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.catalog-autocomplete {
  position: relative;
  flex: 1;
  min-width: 0;
}

.catalog-autocomplete .form-input-sm {
  width: 100%;
}

.catalog-message {
  padding: 8px 10px;
  line-height: 1.5;
  font-size: 13px;
  color: var(--ink-2);
}

.catalog-item-code {
  font-weight: 600;
  min-width: 2.8rem;
  color: var(--text-primary);
}

.catalog-item-name {
  flex: 1;
  color: var(--text-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rate-available-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-income);
  flex-shrink: 0;
}

.currency-type-badge {
  display: inline-block;
  padding: 0.1rem 0.45rem;
  border-radius: 9999px;
  font-size: 0.65rem;
  font-weight: 600;
  letter-spacing: 0.03em;
  border: 1px solid var(--glass-edge);
  text-transform: lowercase;
  flex-shrink: 0;
}

.currency-type-badge--fiat {
  background: var(--glass-accent);
  color: var(--accent-ink);
}

.currency-type-badge--crypto {
  background: color-mix(in srgb, var(--color-cyan) 18%, var(--glass-control));
  color: color-mix(in srgb, var(--ink) 70%, var(--color-cyan));
}

.currency-type-badge--custom {
  background: var(--glass-warning);
  color: var(--warning-ink);
}

.currency-type-badge--catalog {
  background: var(--glass-income);
  color: var(--income-ink);
}

.rate-status-icon {
  font-size: 0.9rem;
  flex-shrink: 0;
  cursor: default;
}

.rate-status-icon--stale {
  color: var(--warning-ink);
}

.rate-status-icon--missing {
  color: var(--expense-ink);
}

.base-currency-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-wrap: wrap;
  padding-bottom: 0.75rem;
  margin-bottom: 0.25rem;
  border-bottom: 1px solid var(--card-border);
}

.base-currency-label {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-secondary);
  white-space: nowrap;
}

.base-currency-value {
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--text-primary);
}

.base-currency-link {
  margin-left: auto;
  font-size: 0.78rem;
  color: var(--accent-ink);
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media (hover: hover) {
  .base-currency-link:hover {
    text-decoration-thickness: 2px;
  }
}

.currency-rate-inline {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--ink-2);
  white-space: nowrap;
  letter-spacing: 0.01em;
}

.currency-rate-inline--stale {
  color: var(--warning-ink);
}

.currency-rate-inline--missing {
  color: var(--expense-ink);
}

.currency-item-info {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  flex: 1;
  min-width: 0;
}

.currency-item-main {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-wrap: wrap;
}

.currency-item-code {
  font-weight: 600;
  color: var(--text-primary);
}

.currency-item-symbol {
  color: var(--text-secondary);
  font-size: 0.85rem;
}

.currency-item-name {
  color: var(--text-label);
  font-size: 0.8rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.currency-item-actions {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  flex-shrink: 0;
}

.add-mode-toggle {
  margin-top: 0.4rem;
  margin-bottom: 0.5rem;
}

.mode-link {
  background: none;
  border: none;
  padding: 0;
  font-size: 0.78rem;
  color: var(--accent-ink);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media (hover: hover) {
  .mode-link:hover {
    text-decoration-thickness: 2px;
  }
}

.manual-rate-form {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  margin-bottom: 1rem;
}

.form-row {
  display: flex;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.form-field {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  flex: 1;
  min-width: 100px;
}

.form-label {
  font-size: 0.75rem;
  font-weight: 500;
  color: var(--text-secondary);
}

.manual-rates-list {
  margin-top: 0.5rem;
  border-top: 1px solid var(--card-border);
  padding-top: 0.75rem;
}

.manual-rates-list-title {
  font-size: 0.75rem;
  font-weight: 600;
  color: var(--text-label);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: 0.5rem;
}

.manual-rate-row {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.35rem 0;
  font-size: 0.82rem;
  border-bottom: 1px solid var(--card-border);
  flex-wrap: wrap;
}

.manual-rate-row:last-child {
  border-bottom: none;
}

.manual-rate-pair {
  font-weight: 600;
  color: var(--text-primary);
  min-width: 5rem;
}

.manual-rate-value {
  font-variant-numeric: tabular-nums;
  color: var(--text-primary);
  min-width: 4rem;
}

.manual-rate-dates {
  flex: 1;
  color: var(--text-label);
  font-size: 0.78rem;
}

.manual-rates-loading,
.manual-rates-empty {
  font-size: 0.82rem;
  color: var(--ink-2);
  margin-top: 0.5rem;
  padding-top: 0.5rem;
  border-top: 1px solid var(--card-border);
}

.rate-history-section {
  margin-top: 1rem;
  border-top: 1px solid var(--card-border);
  padding-top: 0.75rem;
}

.rate-history-toggle {
  background: none;
  border: none;
  padding: 0;
  font-size: 0.78rem;
  color: var(--accent-ink);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media (hover: hover) {
  .rate-history-toggle:hover {
    text-decoration-thickness: 2px;
  }
}

.rate-history-list {
  margin-top: 0.5rem;
}

.rate-history-row {
  display: flex;
  align-items: center;
  gap: 0.65rem;
  padding: 0.3rem 0;
  font-size: 0.8rem;
  border-bottom: 1px solid var(--card-border);
}

.rate-history-row:last-child {
  border-bottom: none;
}

.rate-history-date {
  color: var(--text-secondary);
  min-width: 5.5rem;
  font-variant-numeric: tabular-nums;
}

.rate-history-value {
  font-weight: 600;
  color: var(--text-primary);
  font-variant-numeric: tabular-nums;
  min-width: 4rem;
}

@media (max-width: 640px) {
  .ref-tabs {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    border-radius: var(--r-inner);
  }
  .ref-tabs button { border-radius: var(--r-chip); }
  .ref-pane :deep(.settings-item-row) { flex-wrap: wrap; }
  .ref-pane :deep(.settings-item-row > .input-grow) { flex: 1 1 9rem; }
  .currency-item-actions { flex-wrap: wrap; justify-content: flex-end; max-width: 100%; }
  .currency-item-actions .btn { padding-inline: 8px; }
  .ref-pane :deep(.settings-item) { gap: 8px; flex-wrap: wrap; }
  .currency-item-info { min-width: min(100%, 11ch); }
  .settings-item > .input-grow { flex: 1 1 10rem; }
}

</style>
