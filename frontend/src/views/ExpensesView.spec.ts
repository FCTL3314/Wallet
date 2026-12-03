import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { expect, it, vi } from 'vitest'
import { useReferencesStore } from '../stores/references'
import ExpensesView from './ExpensesView.vue'

const { get, post } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }))
vi.mock('../api/client', () => ({ default: { get, post } }))

it('chooses a category currency independently of the reporting currency and reuses a tag once', async () => {
  const pinia = createPinia()
  setActivePinia(pinia)
  const refs = useReferencesStore()
  refs.currencies = ['EUR', 'USD'].map((code, index) => ({
    id: index + 1, code, name: code, symbol: code, is_custom: true, catalog_id: null,
  }))
  refs.loaded = true
  const category = { id: 1, name: 'Hosting', budgeted_amount: 10, currency_code: 'USD', tags: ['Work'] }
  const plan = { total: 10, totals: { USD: 10 }, unassigned_amount: 0, missing_rates: [] }
  get.mockResolvedValue({ data: {
    ...plan, items: [category], currency: 'USD', by_tag: [{ ...plan, count: 1, tag: 'Work', category_ids: [1] }], stale_rates: [],
  } })
  post.mockResolvedValue({ data: { ...category, id: 2 } })
  const view = mount(ExpensesView, { global: {
    plugins: [pinia],
    stubs: { teleport: true, RouterLink: true, BudgetComparison: true, BaseDataTable: { template: '<div><slot name="actions"/></div>' } },
  } })
  try {
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/analytics/expense-template', { params: { convert_to: 'USD' } })
    await view.get('[data-onboarding="add-expense-btn"] button').trigger('click')
    await view.get('#expense-name').setValue('Phone')
    await view.get('#expense-amount').setValue('9')
    await view.get('#expense-currency').setValue('EUR')
    await view.get('[aria-label="Existing tags"] button').trigger('click')
    await view.get('#expense-tags').setValue('wOrK')
    await view.get('#expense-tags').trigger('keydown.enter')
    await view.get('form').trigger('submit')
    await flushPromises()
    expect(post).toHaveBeenCalledWith('/expense-categories/', {
      name: 'Phone', budgeted_amount: 9, currency_code: 'EUR', tags: ['Work'],
    })
  } finally {
    view.unmount()
  }
})
