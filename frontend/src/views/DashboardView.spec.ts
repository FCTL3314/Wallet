import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, expect, it, vi } from 'vitest'
import { useReferencesStore } from '../stores/references'
import DashboardView from './DashboardView.vue'

const get = vi.hoisted(() => vi.fn())
vi.mock('../api/client', () => ({ default: { get } }))

function mountDashboard() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const refs = useReferencesStore()
  refs.currencies = ['BYN', 'USD'].map((code, index) => ({
    id: index + 1, code, name: code, symbol: code, is_custom: true, catalog_id: null,
  }))
  refs.storageLocations = [{ id: 1, name: 'Bank' }]
  refs.storageAccounts = [{ id: 1, storage_location_id: 1, currency_id: 1, track_balance: true }]
  refs.incomeSources = [{ id: 1, name: 'Salary' }]
  refs.loaded = true
  return mount(DashboardView, { global: {
    plugins: [pinia], stubs: {
      RouterLink: RouterLinkStub,
      DashboardActions: true,
      DashboardWealthCard: true,
      GettingStartedCard: true,
      QuickSetupModal: true,
    },
  } })
}

afterEach(() => {
  get.mockReset()
  vi.useRealTimers()
})

it('summarizes the local month through today and shows the latest income across months', async () => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date(2026, 0, 1, 0, 10))
  get.mockImplementation(async (path: string) => ({
    data: path === '/transactions/summary'
      ? { count: 2, totals: [
        { currency_id: 1, currency_code: 'BYN', amount: 800 },
        { currency_id: 2, currency_code: 'USD', amount: 65 },
      ] }
      : [{ id: 1, date: '2025-12-30', amount: 350, storage_account_id: 1, currency_id: 1, income_source_id: 1 }],
  }))
  const view = mountDashboard()
  try {
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/transactions/summary', {
      params: { type: 'income', date_from: '2026-01-01', date_to: '2026-01-01' },
    })
    expect(get).toHaveBeenCalledWith('/transactions/', {
      params: { type: 'income', sort_by: 'date', sort_order: 'desc', limit: 3, date_to: '2026-01-01' },
    })
    expect(view.text()).toContain('BYN 800.00')
    expect(view.text()).toContain('USD 65.00')
    expect(view.text()).toContain('Salary')
    expect(view.text()).toContain('Bank BYN')
    expect(view.text()).toContain('Dec 30, 2025')
    expect(view.text()).toContain('BYN 350.00')
    expect(get.mock.calls).toHaveLength(2)
  } finally {
    view.unmount()
  }
})

it('retries a failed monthly total without hiding recent entries or presenting a zero', async () => {
  get.mockImplementation(async (path: string) => {
    if (path === '/transactions/summary') throw new Error('offline')
    return { data: [] }
  })
  const view = mountDashboard()
  try {
    await flushPromises()
    expect(view.get('[role="alert"]').text()).toContain('Could not load monthly income.')
    expect(view.text()).toContain('No income recorded yet.')
    expect(view.text()).not.toContain('No income recorded this month.')
    get.mockResolvedValue({ data: { count: 0, totals: [] } })
    await view.get('[role="alert"] button').trigger('click')
    await flushPromises()
    expect(view.text()).toContain('No income recorded this month.')
    expect(get.mock.calls.filter(([path]) => path === '/transactions/')).toHaveLength(1)
  } finally {
    view.unmount()
  }
})
