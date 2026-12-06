<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { balanceSnapshotsApi } from '../api/balanceSnapshots'
import { getErrorMessage } from '../api/errors'
import {
  currenciesApi,
  incomeSourcesApi,
  storageAccountsApi,
  storageLocationsApi,
  type CatalogCurrency,
} from '../api/references'
import { useAuthStore } from '../stores/auth'
import { useNotificationsStore } from '../stores/notifications'
import { useReferencesStore } from '../stores/references'
import { localDateStr } from '../utils/format'
import BaseModal from './BaseModal.vue'

const POPULAR_CODES = ['USD', 'EUR', 'BYN', 'GBP', 'PLN', 'RUB']

const props = defineProps<{ show: boolean }>()
const emit = defineEmits<{ close: []; done: [] }>()

const auth = useAuthStore()
const refs = useReferencesStore()
const notifications = useNotificationsStore()

const catalog = ref<CatalogCurrency[]>([])
const catalogLoading = ref(false)
const search = ref('')
const selectedCode = ref('USD')
const locationName = ref('')
const openingBalance = ref<string>('')
const trackBalance = ref(true)
const sourceName = ref('')
const saving = ref(false)
const saveError = ref('')

async function loadCatalog() {
  if (catalog.value.length || catalogLoading.value) return
  catalogLoading.value = true
  try {
    const { data } = await currenciesApi.catalog({ limit: 80 })
    catalog.value = data
  } catch {
    catalog.value = []
  } finally {
    catalogLoading.value = false
  }
}

watch(() => props.show, (visible) => {
  if (!visible) return
  saveError.value = ''
  search.value = ''
  selectedCode.value = auth.user?.base_currency_code ?? refs.currencies[0]?.code ?? 'USD'
  locationName.value = refs.storageLocations[0]?.name ?? ''
  openingBalance.value = ''
  trackBalance.value = true
  sourceName.value = refs.incomeSources.length ? '' : 'Salary'
  loadCatalog()
})

const currencyOptions = computed(() => {
  const map = new Map<string, { code: string; name: string; catalogId: number | null; existingId: number | null }>()
  for (const item of refs.currencies) {
    map.set(item.code, { code: item.code, name: item.name ?? item.code, catalogId: item.catalog_id, existingId: item.id })
  }
  for (const item of catalog.value) {
    if (!map.has(item.code)) {
      map.set(item.code, { code: item.code, name: item.name, catalogId: item.id, existingId: null })
    }
  }
  return [...map.values()]
})

const popularOptions = computed(() =>
  POPULAR_CODES.map(code => currencyOptions.value.find(item => item.code === code) ?? {
    code, name: code, catalogId: null, existingId: null,
  }),
)

const searchMatches = computed(() => {
  const term = search.value.trim().toLowerCase()
  if (!term) return []
  return currencyOptions.value
    .filter(item => item.code.toLowerCase().includes(term) || item.name.toLowerCase().includes(term))
    .slice(0, 6)
})

const canSubmit = computed(() =>
  Boolean(selectedCode.value.trim() && locationName.value.trim()) &&
  (!openingBalance.value.trim() || Number.isFinite(Number(openingBalance.value))),
)

const dirty = computed(() =>
  Boolean(locationName.value.trim() || openingBalance.value.trim() || search.value.trim()),
)

async function ensureCurrency(code: string): Promise<number> {
  const existing = refs.currencyByCode(code)
  if (existing) return existing.id
  const fromLoaded = catalog.value.find(item => item.code === code)
  if (fromLoaded) {
    const { data } = await currenciesApi.create({ catalog_id: fromLoaded.id })
    return data.id
  }
  const { data: searched } = await currenciesApi.catalog({ search: code, limit: 10 })
  const exact = searched.find(item => item.code.toUpperCase() === code.toUpperCase())
  if (exact) {
    const { data } = await currenciesApi.create({ catalog_id: exact.id })
    return data.id
  }
  const { data } = await currenciesApi.create({ code: code.toUpperCase(), symbol: code.toUpperCase() })
  return data.id
}

async function submit() {
  if (!canSubmit.value || saving.value) return
  saving.value = true
  saveError.value = ''
  try {
    const code = selectedCode.value.trim().toUpperCase()
    const locLabel = locationName.value.trim()
    const currencyId = await ensureCurrency(code)

    if (!auth.user?.base_currency_code) {
      await auth.updateBaseCurrency(code).catch(() => null)
    }

    const existingLoc = refs.storageLocations.find(item => item.name.toLowerCase() === locLabel.toLowerCase())
    const locationId = existingLoc ? existingLoc.id : (await storageLocationsApi.create({ name: locLabel })).data.id

    const existingAcc = refs.storageAccounts.find(
      item => item.storage_location_id === locationId && item.currency_id === currencyId,
    )
    const accountId = existingAcc
      ? existingAcc.id
      : (await storageAccountsApi.create({
        storage_location_id: locationId,
        currency_id: currencyId,
        track_balance: trackBalance.value,
      })).data.id

    const trimmedBalance = openingBalance.value.trim()
    if (trackBalance.value && trimmedBalance !== '') {
      await balanceSnapshotsApi.create({
        storage_account_id: accountId,
        date: localDateStr(),
        amount: trimmedBalance,
      })
    }

    const trimmedSource = sourceName.value.trim()
    if (trimmedSource && !refs.incomeSources.some(item => item.name.toLowerCase() === trimmedSource.toLowerCase())) {
      await incomeSourcesApi.create({ name: trimmedSource })
    }

    await refs.fetchAll()
    notifications.add({
      type: 'success',
      title: 'Account ready',
      message: `${locLabel} ${code} has been added to your wallet.`,
    })
    emit('done')
    emit('close')
  } catch (error) {
    saveError.value = getErrorMessage(error)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseModal
    :show="show"
    title="Quick account setup"
    submit-label="Create account"
    :submitting="saving"
    :submit-disabled="!canSubmit"
    :submit-error="saveError"
    :dirty="dirty"
    @close="emit('close')"
    @submit="submit"
  >
    <p class="qs-intro">
      Set up a currency, bank or wallet, and optional starting balance in one step.
    </p>

    <div class="form-group">
      <label for="qs-currency-search">1. Currency</label>
      <div class="qs-chips" role="group" aria-label="Popular currencies">
        <button
          v-for="option in popularOptions"
          :key="option.code"
          type="button"
          class="qs-chip"
          :class="{ 'qs-chip--active': selectedCode === option.code }"
          :aria-pressed="selectedCode === option.code"
          @click="selectedCode = option.code; search = ''"
        >
          {{ option.code }}
        </button>
      </div>
      <input
        id="qs-currency-search"
        v-model="search"
        type="search"
        class="form-input-sm qs-search"
        placeholder="Or search another currency (e.g. CHF, JPY, BTC)…"
        @keydown.enter.prevent="searchMatches[0] && (selectedCode = searchMatches[0].code, search = '')"
      />
      <div v-if="searchMatches.length" class="qs-matches">
        <button
          v-for="match in searchMatches"
          :key="match.code"
          type="button"
          class="qs-match"
          @click="selectedCode = match.code; search = ''"
        >
          <strong>{{ match.code }}</strong>
          <span class="muted">{{ match.name }}</span>
        </button>
      </div>
      <small class="qs-hint">Selected: <strong>{{ selectedCode }}</strong></small>
    </div>

    <div class="form-group">
      <label for="qs-location">2. Bank, card or wallet name</label>
      <input
        id="qs-location"
        v-model="locationName"
        data-initial-focus
        type="text"
        maxlength="100"
        placeholder="e.g. Main bank, Revolut, Cash"
        required
      />
    </div>

    <div class="form-group qs-toggle-row">
      <div class="qs-toggle-text">
        <span class="qs-toggle-title">Track balance for this account</span>
        <small class="qs-hint">Turn off if you only receive salary here and track savings elsewhere.</small>
      </div>
      <label class="switch">
        <input v-model="trackBalance" type="checkbox" aria-label="Track balance for this account" />
        <span />
      </label>
    </div>

    <div v-if="trackBalance" class="form-group">
      <label for="qs-balance">3. Current balance in {{ selectedCode }} (optional)</label>
      <input
        id="qs-balance"
        v-model="openingBalance"
        type="number"
        step="0.00000001"
        placeholder="0.00"
      />
      <small class="qs-hint">Saved as your opening snapshot for today. You can skip and add it later.</small>
    </div>

    <div v-if="!refs.incomeSources.length" class="form-group">
      <label for="qs-source">4. First income source (optional)</label>
      <input
        id="qs-source"
        v-model="sourceName"
        type="text"
        maxlength="100"
        placeholder="e.g. Salary, Freelance"
      />
    </div>
  </BaseModal>
</template>

<style scoped>
.qs-intro {
  margin: -8px 0 18px;
  font-size: 13.5px;
  line-height: 1.5;
  color: var(--ink-2);
}

.qs-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.qs-chip {
  padding: 6px 12px;
  border-radius: var(--r-pill);
  border: 1px solid var(--glass-edge);
  background: var(--glass-control);
  color: var(--ink-2);
  font-size: 12.5px;
  font-weight: 600;
  font-family: var(--font-mono);
  transition: background var(--t-fast) var(--ease), color var(--t-fast) var(--ease), border-color var(--t-fast) var(--ease);
}

.qs-chip--active {
  background: var(--glass-accent);
  border-color: var(--accent);
  color: var(--accent-ink);
}

@media (hover: hover) {
  .qs-chip:hover {
    border-color: var(--accent);
    color: var(--ink);
  }
}

.qs-search {
  width: 100%;
}

.qs-matches {
  display: grid;
  gap: 2px;
  margin-top: 6px;
  padding: 4px;
  border-radius: var(--r-inner);
  border: 1px solid var(--hairline-strong);
  background: var(--surface);
}

.qs-match {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border-radius: 8px;
  font-size: 13px;
  text-align: left;
}

@media (hover: hover) {
  .qs-match:hover {
    background: var(--glass-control);
  }
}

.qs-hint {
  display: block;
  margin-top: 5px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--ink-3);
}

.qs-toggle-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 12px 14px;
  border-radius: var(--r-inner);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
}

.qs-toggle-text {
  min-width: 0;
}

.qs-toggle-title {
  display: block;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink);
}

.qs-toggle-row .qs-hint {
  margin-top: 2px;
}

.qs-toggle-row .switch {
  flex-shrink: 0;
  margin: 0;
}
</style>
