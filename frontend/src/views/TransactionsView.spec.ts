import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, expect, it, vi } from 'vitest'
import { useReferencesStore } from '../stores/references'
import type { TransactionFilters } from '../api/transactions'
import TransactionsView from './TransactionsView.vue'

const get = vi.hoisted(() => vi.fn())
vi.mock('../api/client', () => ({ default: { get } }))

afterEach(() => {
  vi.unstubAllGlobals()
  get.mockReset()
})

it('uses a fresh income history independently of the visible ledger and preserves the manual draft', async () => {
  const recent = { storage_account_id: 2, income_source_id: 3, amount: 900, description: 'Old note' }
  get.mockImplementation(async (path: string, options?: { params: TransactionFilters }) => {
    if (path === '/analytics/date-range') return { data: { min_date: '2025-01-01', max_date: '2025-01-31' } }
    if (path === '/transactions/summary') return { data: { totals: [], count: 0 } }
    return { data: options?.params.sort_by === 'date' ? [recent, recent] : [] }
  })
  vi.stubGlobal('IntersectionObserver', class { observe() {} disconnect() {} })
  const pinia = createPinia()
  setActivePinia(pinia)
  const refs = useReferencesStore()
  refs.storageLocations = [{ id: 1, name: 'Bank' }]
  refs.currencies = ['USD', 'EUR'].map((code, index) => ({ id: index + 1, code, name: code, symbol: code, is_custom: true, catalog_id: null }))
  refs.storageAccounts = [1, 2].map(id => ({ id, currency_id: id, storage_location_id: 1, track_balance: true }))
  refs.incomeSources = [{ id: 3, name: 'Payroll' }]
  refs.loaded = true
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: TransactionsView }] })
  await router.push('/')
  const view = mount(TransactionsView, { global: {
    plugins: [pinia, router],
    stubs: { teleport: true, BaseDataTable: true, BaseStatCard: true, PeriodFilterBar: { template: '<div><slot name="middle"/><slot/></div>' } },
  } })
  try {
    await flushPromises()
    await view.get('[aria-label="Filter by income source"]').setValue(3)
    await view.get('[data-onboarding="add-income-btn"] button').trigger('click')
    await flushPromises()
    const request = get.mock.calls.find(([, options]) => options?.params?.sort_by === 'date')?.[1].params
    expect(request).toMatchObject({ type: 'income', income_source_id: 3, sort_order: 'desc' })
    expect(request.date_from).toBeUndefined()
    expect(request.date_to).not.toBe('2025-01-31')
    const shortcuts = view.findAll('[aria-label="Recent income shortcuts"] button')
    expect(shortcuts.map(button => button.text())).toEqual(['Payroll → Bank EUR'])
    await view.get('#income-date').setValue('2025-02-20')
    await view.get('#income-amount').setValue('175')
    await view.get('[aria-label="Recent income shortcuts"] button').trigger('click')

    expect(view.get<HTMLSelectElement>('#income-account').element.value).toBe('2')
    expect(view.get<HTMLSelectElement>('#income-source').element.value).toBe('3')
    expect(view.get('label[for="income-amount"]').text()).toBe('Amount (EUR)')
    expect(view.get<HTMLInputElement>('#income-date').element.value).toBe('2025-02-20')
    expect(view.get<HTMLInputElement>('#income-amount').element.value).toBe('175')
    expect(view.get<HTMLDetailsElement>('details').element.open).toBe(false)
    expect(view.get<HTMLInputElement>('#income-description').element.value).toBe('')
  } finally {
    view.unmount()
  }
})
