import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, expect, it, vi } from 'vitest'
import { useReferencesStore } from '../stores/references'
import DashboardActions from './DashboardActions.vue'

const get = vi.hoisted(() => vi.fn())
vi.mock('../api/client', () => ({ default: { get } }))

beforeEach(() => {
  setActivePinia(createPinia())
  get.mockReset()
})

function openActions() {
  return mount(DashboardActions, { props: { empty: false }, global: { stubs: { RouterLink: RouterLinkStub } } })
}

it('keeps new-entry actions available while the last reconciliation loads', async () => {
  let resolve!: (value: unknown) => void
  get.mockReturnValue(new Promise(done => { resolve = done }))
  const view = openActions()
  expect(view.findAllComponents(RouterLinkStub).map(link => link.props('to')))
    .toEqual(['/balance-snapshots?create=1', '/transactions?create=1'])
  resolve({ data: { date: '2026-03-01', recorded_count: 2, tracked_count: 3 } })
  await flushPromises()
  expect(view.text()).toContain('2 of 3 tracked accounts')
  expect(view.findAllComponents(RouterLinkStub).map(link => link.props('to'))).toContain('/balance-snapshots?review=latest')
  expect(view.findAllComponents(RouterLinkStub).map(link => link.props('to'))).toContainEqual({
    path: '/balance-snapshots', query: { review: '2026-03-01', complete: '1' },
  })
  view.unmount()
})

it('omits the completion link for a fully recorded day', async () => {
  get.mockResolvedValue({ data: { date: '2026-03-01', recorded_count: 2, tracked_count: 2 } })
  const view = openActions()
  await flushPromises()
  expect(view.text()).not.toContain('Complete for')
  view.unmount()
})

const completeReview = {
  date: '2026-04-04', previous_date: '2026-03-19', tracked_count: 2, recorded_count: 2,
  comparable_count: 2, reporting_currency: 'BYN', estimated_spending: 125.5,
}

it.each([[0, 'BYN 0.00'], [125.5, 'BYN 125.50']])('shows estimated spending of %s for the exact interval', async (estimate, amount) => {
  get.mockResolvedValue({ data: { ...completeReview, estimated_spending: estimate } })
  const view = openActions()
  await flushPromises()
  const row = view.get('.review-spending')
  expect(row.text()).toContain(`Estimated spending ${amount}`)
  expect(row.findAll('time').map(time => time.attributes('datetime'))).toEqual(['2026-03-19', '2026-04-04'])
  view.unmount()
})

it.each([
  { estimated_spending: null }, { previous_date: null }, { comparable_count: 1 }, { reporting_currency: null },
])('omits estimated spending when an interval or estimate is unavailable', async partial => {
  get.mockResolvedValue({ data: { ...completeReview, ...partial } })
  const view = openActions()
  await flushPromises()
  expect(view.text()).not.toContain('Estimated spending')
  view.unmount()
})

it('offers account setup to a new user and tracking settings for income-only accounts', async () => {
  get.mockResolvedValue({ data: null })
  const refs = useReferencesStore()
  refs.loaded = true
  const view = openActions()
  await flushPromises()
  expect(view.getComponent(RouterLinkStub).props('to')).toBe('/references?tab=accounts')
  refs.storageAccounts = [{ id: 1, currency_id: 1, storage_location_id: 1, track_balance: false }]
  await flushPromises()
  expect(view.findAllComponents(RouterLinkStub).map(link => link.props('to')))
    .toEqual(['/transactions?create=1', '/references?tab=accounts'])
  view.unmount()
})
