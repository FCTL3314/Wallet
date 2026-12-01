import { defineStore } from 'pinia'
import { ref, computed, watch } from 'vue'
import {
  currenciesApi, storageLocationsApi, storageAccountsApi, incomeSourcesApi,
  type Currency, type StorageLocation, type StorageAccount, type IncomeSource,
} from '../api/references'
import { getErrorMessage } from '../api/errors'
import { useAuthStore } from './auth'

export const useReferencesStore = defineStore('references', () => {
  const auth = useAuthStore()
  const currencies = ref<Currency[]>([])
  const storageLocations = ref<StorageLocation[]>([])
  const storageAccounts = ref<StorageAccount[]>([])
  const incomeSources = ref<IncomeSource[]>([])
  const loaded = ref(false)
  const error = ref<string | null>(null)
  let latestRequest = 0

  watch(() => auth.user?.id, () => {
    latestRequest++
    currencies.value = []
    storageLocations.value = []
    storageAccounts.value = []
    incomeSources.value = []
    loaded.value = false
    error.value = null
  }, { flush: 'sync' })

  const _currencyById = computed(() => new Map(currencies.value.map((c) => [c.id, c])))
  const _currencyByCode = computed(() => new Map(currencies.value.map((c) => [c.code, c])))
  const _locationById = computed(() => new Map(storageLocations.value.map((l) => [l.id, l])))
  const _accountById = computed(() => new Map(storageAccounts.value.map((a) => [a.id, a])))
  const _incomeSourceById = computed(() => new Map(incomeSources.value.map((s) => [s.id, s])))

  async function fetchAll() {
    if (!auth.user) return
    const request = ++latestRequest
    error.value = null
    try {
      const [c, sl, sa, is_] = await Promise.all([
        currenciesApi.list(),
        storageLocationsApi.list(),
        storageAccountsApi.list(),
        incomeSourcesApi.list(),
      ])
      if (request !== latestRequest) return
      currencies.value = c.data
      storageLocations.value = sl.data
      storageAccounts.value = sa.data
      incomeSources.value = is_.data
      loaded.value = true
    } catch (e) {
      if (request === latestRequest) error.value = getErrorMessage(e)
    }
  }

  function currencyById(id: number) {
    return _currencyById.value.get(id)
  }

  function currencyByCode(code: string) {
    return _currencyByCode.value.get(code)
  }

  function storageAccountLabel(acc: StorageAccount) {
    const loc = _locationById.value.get(acc.storage_location_id)
    const cur = _currencyById.value.get(acc.currency_id)
    return `${loc?.name ?? '?'} ${cur?.code ?? '?'}`
  }

  function storageAccountLabelById(id: number): string {
    const acc = _accountById.value.get(id)
    return acc ? storageAccountLabel(acc) : '?'
  }

  function incomeSourceById(id: number) {
    return _incomeSourceById.value.get(id)
  }

  return {
    currencies, storageLocations, storageAccounts, incomeSources,
    loaded, error, fetchAll, currencyById, currencyByCode, storageAccountLabel, storageAccountLabelById,
    incomeSourceById,
  }
})
