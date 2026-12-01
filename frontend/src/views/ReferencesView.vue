<script setup lang="ts">
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useReferencesStore } from '../stores/references'
import { usePreferredCurrency } from '../composables/useConversionTarget'
import { useNotificationsStore } from '../stores/notifications'
import {
  currenciesApi, storageLocationsApi, storageAccountsApi, incomeSourcesApi,
  type Currency, type StorageLocation, type IncomeSource, type CatalogCurrency,
  type RateInfo,
} from '../api/references'
import { fmtRate, localDateStr } from '../utils/format'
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
  { id: 'locations',  label: 'Storage Locations' },
  { id: 'accounts',   label: 'Storage Accounts' },
  { id: 'income',     label: 'Income sources' },
]
const DEFAULT_TAB: ReferencesTab = 'currencies'
const SYSTEM_RATE_CURRENCY = 'USD'

const route = useRoute()
const router = useRouter()
const refs = useReferencesStore()
const notifications = useNotificationsStore()
const fetchAll = () => refs.fetchAll()

const baseCurrencyCode = usePreferredCurrency()
const baseCurrency = computed(
  () => refs.currencies.find((c) => c.code === baseCurrencyCode.value) ?? null
)

function isReferencesTab(value: unknown): value is ReferencesTab {
  return REF_TABS.some((tab) => tab.id === value)
}

const activeTab = computed<ReferencesTab>({
  get: () => (isReferencesTab(route.query.tab) ? route.query.tab : DEFAULT_TAB),
  set: (value) => {
    router.replace({ query: { ...route.query, tab: value } })
  },
})

const locationCrud = useCrudSection(storageLocationsApi, fetchAll)
const accountCrud = useCrudSection(storageAccountsApi, fetchAll)
const sourceCrud = useCrudSection(incomeSourcesApi, fetchAll)

function warnIncomplete(message: string) {
  notifications.add({ type: 'warning', title: 'Nothing to add', message })
}

const addMode = ref<'catalog' | 'custom'>('catalog')

const catalogSearch = ref('')
const selectedCatalog = ref<CatalogCurrency | null>(null)

const showCatalogDropdown = ref(false)

let catalogDebounce: ReturnType<typeof setTimeout> | null = null

const {data: catalog, loading: catalogLoading, execute: fetchCatalog} = useAsync(async () => {
  const search = catalogSearch.value.trim()
  const { data } = await currenciesApi.catalog(search ? { search, limit: 20 } : { limit: 50 })
  return search === catalogSearch.value.trim() ? data : []
})
const filteredCatalog = computed(() => (catalog.value ?? []).filter(item => !refs.currencyByCode(item.code)))

watch(catalogSearch, () => {
  if (catalogDebounce) clearTimeout(catalogDebounce)
  catalog.value = null
  if (!selectedCatalog.value) catalogDebounce = setTimeout(fetchCatalog, 200)
})

onBeforeUnmount(() => {
  if (catalogDebounce) clearTimeout(catalogDebounce)
})

function onCatalogInputFocus() {
  showCatalogDropdown.value = true
  if (!catalog.value && !catalogLoading.value) fetchCatalog()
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

const canAddCurrency = computed(() =>
  addMode.value === 'catalog'
    ? selectedCatalog.value !== null
    : Boolean(newCustom.value.code.trim() && newCustom.value.symbol.trim())
)

function switchToCustom() {
  addMode.value = 'custom'
  selectedCatalog.value = null
  catalogSearch.value = ''
}

function switchToCatalog() {
  addMode.value = 'catalog'
  newCustom.value = { code: '', symbol: '', name: '' }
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

function emptyManualRateForm(toCode: string) {
  return {
    to_code: toCode,
    rate: null as number | null,
    valid_from: localDateStr(),
    valid_to: '',
  }
}

const manualRateForm = ref(emptyManualRateForm(''))

const manualRateTargets = computed(() =>
  refs.currencies.filter((c) => c.id !== manualRateModalCurrency.value?.id)
)

watch(manualRateForm, () => { manualRateError.value = '' }, { deep: true })

async function openManualRatesModal(c: Currency) {
  manualRateModalCurrency.value = c
  const target = manualRateTargets.value.find(target => target.code === baseCurrencyCode.value)
  manualRateForm.value = emptyManualRateForm(target?.code ?? manualRateTargets.value[0]?.code ?? '')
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

  manualRateForm.value = emptyManualRateForm(manualRateForm.value.to_code)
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

watch([() => route.query.openRates, () => refs.currencies], ([id]) => {
  const currency = refs.currencyById(Number(id))
  if (currency && manualRateModalCurrency.value?.id !== currency.id) openManualRatesModal(currency)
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
const availableAccountCurrencies = computed(() => {
  const locationId = newAccount.value.storage_location_id
  const tracked = new Set(refs.storageAccounts.filter(account => account.storage_location_id === locationId).map(account => account.currency_id))
  return refs.currencies.filter(currency => !tracked.has(currency.id))
})
watch(availableAccountCurrencies, currencies => {
  if (!currencies.some(currency => currency.id === newAccount.value.currency_id)) newAccount.value.currency_id = 0
})
const canAddAccount = computed(() => !!newAccount.value.storage_location_id && !!newAccount.value.currency_id)
const accountHint = computed(() => {
  if (!refs.storageLocations.length) return 'Add a storage location first.'
  if (!refs.currencies.length) return 'Add a currency first.'
  if (!availableAccountCurrencies.value.length) return 'This location already has an account in every currency you track.'
  return 'Choose a location and currency to add an account.'
})

async function addAccount() {
  if (!canAddAccount.value) {
    warnIncomplete('Pick both a storage location and a currency first.')
    return
  }
  await accountCrud.add(newAccount.value)
  newAccount.value = { storage_location_id: 0, currency_id: 0 }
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
  <BaseCard class="ref-tabs-card">
    <div class="segmented ref-tabs" role="group" aria-label="Reference sections">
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

  <div class="ref-pane">

    <BaseCard v-if="activeTab === 'currencies'" data-onboarding="currencies-section" title="Currencies">
      <div class="base-currency-row">
        <span class="base-currency-label">Base currency</span>
        <span class="base-currency-value">
          {{ baseCurrencyCode || 'No currencies yet' }}<template v-if="baseCurrency?.name"> — {{ baseCurrency.name }}</template>
        </span>
        <RouterLink class="base-currency-link" :to="{ path: '/settings', query: { tab: 'general' } }">
          Change in Settings
        </RouterLink>
      </div>

      <div class="settings-item-row">
        <template v-if="addMode === 'catalog'">
          <div class="catalog-autocomplete" @focusout="onCatalogFocusOut" @keydown.esc="showCatalogDropdown = false">
            <input
              v-model="catalogSearch"
              class="form-input-sm"
              placeholder="Search currency (e.g. USD, Euro)"
              :aria-busy="catalogLoading"
              aria-label="Search currencies"
              @focus="onCatalogInputFocus"
              @input="selectedCatalog = null"
            />
            <div v-if="showCatalogDropdown && filteredCatalog.length" class="catalog-dropdown">
              <button
                v-for="item in filteredCatalog"
                :key="item.id"
                type="button"
                class="catalog-dropdown-item"
                @click="selectCatalogItem(item)"
              >
                <span class="catalog-item-code">{{ item.code }}</span>
                <span class="catalog-item-name">{{ item.name }}</span>
                <span class="currency-type-badge" :class="`currency-type-badge--${item.currency_type}`">
                  {{ item.currency_type }}
                </span>
                <span v-if="item.has_rates" class="rate-available-dot" title="Exchange rates available" />
              </button>
            </div>
          </div>
          <BaseButton variant="primary" size="sm" :disabled="!canAddCurrency" :loading="currencySaving" @click="addCurrency">Add</BaseButton>
        </template>
        <template v-else>
          <input v-model="newCustom.code" aria-label="Currency code" maxlength="10" placeholder="Code (USD)" class="form-input-sm input-grow" />
          <input v-model="newCustom.symbol" aria-label="Currency symbol" maxlength="5" placeholder="Symbol ($)" class="form-input-sm input-symbol" />
          <input v-model="newCustom.name" aria-label="Currency name" maxlength="100" placeholder="Name (optional)" class="form-input-sm input-grow" />
          <BaseButton variant="primary" size="sm" :disabled="!canAddCurrency" :loading="currencySaving" @click="addCurrency">Add</BaseButton>
        </template>
      </div>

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
                <span class="currency-item-symbol">({{ c.symbol }})</span>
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
                class="rates-btn"
                :aria-label="`Manage exchange rates for ${c.code}`"
                title="Manage manual exchange rates"
                @click="openManualRatesModal(c)"
              >Rates</button>
              <EditDeleteActions @edit="openEditCurrency(c)" @confirm="deleteCurrency(c.id)" />
            </div>
          </template>
        </div>
      </TransitionGroup>
    </BaseCard>

    <SettingsSection
      v-if="activeTab === 'locations'"
      data-onboarding="storage-locations-section"
      title="Storage Locations"
      :items="refs.storageLocations"
      :add-disabled="!canAddLocation"
      add-hint="Enter a location name to add it."
      @add="addLocation"
    >
      <template #add-form>
        <input v-model="newLocation" placeholder="Name" class="form-input-sm input-grow" aria-label="Storage location name" />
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
          <EditDeleteActions @edit="openEditLocation(l)" @confirm="deleteLocation(l.id)" />
        </template>
      </template>
    </SettingsSection>

    <SettingsSection
      v-if="activeTab === 'accounts'"
      data-onboarding="storage-accounts-section"
      title="Storage Accounts"
      :items="refs.storageAccounts"
      :add-disabled="!canAddAccount"
      :add-hint="accountHint"
      @add="addAccount"
    >
      <template #add-form>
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
        <span>{{ refs.storageAccountLabel(a) }}</span>
        <BaseConfirmButton @confirm="deleteAccount(a.id)" />
      </template>
    </SettingsSection>

    <SettingsSection
      v-if="activeTab === 'income'"
      data-onboarding="income-sources-section"
      title="Income Sources"
      :items="refs.incomeSources"
      :add-disabled="!canAddSource"
      add-hint="Enter an income source name to add it."
      @add="addSource"
    >
      <template #add-form>
        <input v-model="newSource" placeholder="Name" class="form-input-sm input-grow" aria-label="Income source name" />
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
          <EditDeleteActions @edit="openEditSource(s)" @confirm="deleteSource(s.id)" />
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
    <div class="manual-rate-form">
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
          <p v-if="!manualRateTargets.length" class="muted">Add a second currency to set a rate.</p>
          <select id="manual-rate-to" v-model="manualRateForm.to_code" class="form-input-sm">
            <option v-for="c in manualRateTargets" :key="c.code" :value="c.code">
              {{ c.code }}<template v-if="c.name"> — {{ c.name }}</template>
            </option>
          </select>
        </div>
        <div class="form-field">
          <label class="form-label" for="manual-rate-value">Rate</label>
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
        <BaseConfirmButton @confirm="deleteManualRate(mr.id)" />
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
</template>

<style scoped>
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

.catalog-dropdown {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  right: 0;
  background: var(--card-bg);
  border: 1px solid var(--card-border);
  border-radius: 10px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.10);
  z-index: 100;
  max-height: 240px;
  overflow-y: auto;
}

.catalog-dropdown-item {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  width: 100%;
  padding: 0.45rem 0.75rem;
  background: none;
  border: none;
  cursor: pointer;
  text-align: left;
  font-size: 0.82rem;
  color: var(--text-primary);
  transition: background 0.1s;
}

@media (hover: hover) {
  .catalog-dropdown-item:hover {
    background: rgba(var(--color-accent-rgb), 0.07);
  }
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
  text-transform: lowercase;
  flex-shrink: 0;
}

.currency-type-badge--fiat {
  background: rgba(var(--color-accent-rgb), 0.12);
  color: var(--color-accent);
  border: 1px solid rgba(var(--color-accent-rgb), 0.30);
}

.currency-type-badge--crypto {
  background: rgba(76, 190, 203, 0.12);
  color: var(--color-cyan);
  border: 1px solid rgba(76, 190, 203, 0.30);
}

.currency-type-badge--custom {
  background: rgba(224, 184, 74, 0.12);
  color: #b45309;
  border: 1px solid rgba(224, 184, 74, 0.30);
}

.currency-type-badge--catalog {
  background: rgba(74, 170, 128, 0.10);
  color: var(--color-income);
  border: 1px solid rgba(74, 170, 128, 0.25);
}

.rate-status-icon {
  font-size: 0.9rem;
  flex-shrink: 0;
  cursor: default;
}

.rate-status-icon--stale {
  color: var(--color-warning);
}

.rate-status-icon--missing {
  color: var(--color-expense);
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
  color: var(--color-accent);
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media (hover: hover) {
  .base-currency-link:hover {
    color: var(--color-accent-light);
  }
}

.currency-rate-inline {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  color: var(--text-placeholder);
  white-space: nowrap;
  letter-spacing: 0.01em;
}

.currency-rate-inline--stale {
  color: var(--color-warning);
}

.currency-rate-inline--missing {
  color: var(--color-expense);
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

.rates-btn {
  padding: 0.2rem 0.6rem;
  font-size: 0.75rem;
  font-weight: 500;
  border-radius: 6px;
  border: 1px solid var(--card-border);
  background: rgba(var(--color-accent-rgb), 0.08);
  color: var(--color-accent);
  cursor: pointer;
  transition: background 0.15s, border-color 0.15s;
}

@media (hover: hover) {
  .rates-btn:hover {
    background: rgba(var(--color-accent-rgb), 0.15);
    border-color: rgba(var(--color-accent-rgb), 0.40);
  }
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
  color: var(--color-accent);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media (hover: hover) {
  .mode-link:hover {
    color: var(--color-accent-light);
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
  color: var(--text-placeholder);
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
  color: var(--color-accent);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}

@media (hover: hover) {
  .rate-history-toggle:hover {
    color: var(--color-accent-light);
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

</style>
