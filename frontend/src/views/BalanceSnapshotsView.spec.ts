import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { expect, it, vi } from 'vitest'
import BalanceSnapshotsView from './BalanceSnapshotsView.vue'
import { useReferencesStore } from '../stores/references'
import type { Reconciliation, ReconciliationAccount } from '../types/reconciliation'

const api = vi.hoisted(() => ({ reconciliation: vi.fn(), reconcile: vi.fn() }))
vi.mock('../api/balanceSnapshots', () => ({ balanceSnapshotsApi: api }))
vi.mock('../api/analytics', () => ({ analyticsApi: {
  balanceBreakdown: async () => ({ data: { accounts: [], totals: {} } }),
  balanceByStorage: async () => ({ data: [] }),
  snapshotTimeline: async () => ({ data: [] }),
  dateRange: async () => ({ data: { min_date: null, max_date: null } }),
} }))
vi.mock('../composables/useSuccessAnimation', () => ({ useSuccessAnimation: () => ({ spawn: vi.fn() }) }))

const opening = '2026-03-31'
const closing = '2026-04-30'
const missing: ReconciliationAccount = {
  account_id: 1, currency: 'USD', label: 'Bank USD', track_balance: true, delta: null,
  previous_date: '2026-03-01', previous_amount: 10, previous_amount_text: '10',
  amount: null, amount_text: null, last_recorded_date: '2026-04-05', last_recorded_amount: 40,
}
const report: Reconciliation = {
  date: closing, previous_date: opening, income_by_currency: {}, comparable_count: 0,
  tracked_count: 1, recorded_count: 0, estimated_spending: null, reporting_currency: 'EUR',
  accounts: [missing, { ...missing, account_id: 2, label: 'Cash USD', track_balance: false }],
}

async function openBalances(query: Record<string, string>) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const refs = useReferencesStore()
  refs.storageAccounts = [{ id: 1, storage_location_id: 1, currency_id: 1, track_balance: true }]
  refs.loaded = true
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/balance-snapshots', component: BalanceSnapshotsView }] })
  await router.push({ path: '/balance-snapshots', query })
  const view = mount(BalanceSnapshotsView, { attachTo: document.body, global: {
    plugins: [pinia, router],
    stubs: { teleport: true, BaseDataTable: true, PeriodFilterBar: true },
  } })
  await flushPromises()
  return view
}

it('fills a missing opening measurement and returns to the original comparison in its reporting currency', async () => {
  const openingReport = { ...report, date: opening, previous_date: null }
  api.reconciliation.mockResolvedValueOnce({ data: report })
    .mockResolvedValueOnce({ data: openingReport })
    .mockResolvedValueOnce({ data: {
      ...report, accounts: [{ ...missing, previous_date: opening, previous_amount: 0, previous_amount_text: '0' }],
    } })
  api.reconcile.mockResolvedValueOnce({ data: openingReport })
  const view = await openBalances({ review: closing, from: opening, convert_to: 'EUR' })
  try {
    expect(view.findAll('button[aria-label^="Record balance for Bank USD on"]')).toHaveLength(2)
    expect(view.find('button[aria-label^="Record balance for Cash USD on"]').exists()).toBe(false)
    await view.get('button[aria-label*="Mar 31"]').trigger('click')
    await flushPromises()
    const input = view.get('#reconciliation-1')
    expect(document.activeElement).toBe(input.element)
    expect(view.find('#reconciliation-2').exists()).toBe(false)
    expect(view.find('#reconciliation-date').exists()).toBe(false)
    await input.setValue('0')
    await view.get('form').trigger('submit')
    await flushPromises()
    expect(api.reconcile).toHaveBeenLastCalledWith(opening, [{ account_id: 1, amount: '0', expected_amount: null }])
    expect(api.reconciliation).toHaveBeenLastCalledWith(closing, opening, 'EUR')
    expect(view.find('button[aria-label*="Mar 31"]').exists()).toBe(false)
    expect(view.find('button[aria-label*="Apr 30"]').exists()).toBe(true)
  } finally { view.unmount() }
})

it('opens only missing closing balances from Home and returns to the summary when cancelled', async () => {
  api.reconciliation.mockResolvedValue({ data: report })
  const view = await openBalances({ review: closing, complete: '1' })
  try {
    expect(view.get('time').attributes('datetime')).toBe(closing)
    expect(view.find('#reconciliation-1').exists()).toBe(true)
    expect(view.find('#reconciliation-2').exists()).toBe(false)
    await view.findAll('button').find(button => button.text() === 'Back to summary')!.trigger('click')
    await flushPromises()
    expect(api.reconciliation).toHaveBeenLastCalledWith(closing, opening, 'EUR')
    expect(view.find('button[aria-label*="Apr 30"]').exists()).toBe(true)
  } finally { view.unmount() }
})
