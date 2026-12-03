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
