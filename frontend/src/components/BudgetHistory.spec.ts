import { flushPromises, mount } from '@vue/test-utils'
import { expect, it, vi } from 'vitest'
import type { BudgetHistory as HistoryResponse } from '../types/budget'
import BudgetHistory from './BudgetHistory.vue'

const { get } = vi.hoisted(() => ({ get: vi.fn() }))
vi.mock('../api/client', () => ({ default: { get } }))

const initial = { amount: 100, currency_code: 'USD' }
const middle = { amount: 150, currency_code: 'USD' }
const final = { amount: 120, currency_code: 'USD' }
const category = {
  category_id: 1, category_name: 'Transport', before: initial, after: final, currency: 'USD', delta: 20, pct: 20,
}
const history: HistoryResponse = {
  currency: 'USD', delta: 20, pct: 10, started_at: '2026-01-10T12:00:00Z', as_of: '2026-03-01', stale_rates: [],
  before: { total: 200, totals: { USD: 200 }, unassigned_amount: 0, missing_rates: [] },
  after: { total: 220, totals: { USD: 220 }, unassigned_amount: 0, missing_rates: [] },
  by_category: [category],
  changes: [
    { ...category, id: 3, changed_at: '2026-02-01T09:00:00Z', before: middle, delta: -30, pct: -20, plan_before: 250, plan_after: 220 },
    { ...category, id: 2, changed_at: '2026-01-20T09:00:00Z', after: middle, delta: 50, pct: 50, plan_before: 200, plan_after: 250 },
  ],
}

it('opens individual edits from the net change and reloads when the plan changes', async () => {
  get.mockResolvedValue({ data: history })
  const items = [{ id: 1, name: 'Transport', budgeted_amount: 120, currency_code: 'USD', tags: [] }]
  const view = mount(BudgetHistory, {
    props: { currency: 'USD', items },
    global: { stubs: { PeriodFilterBar: true } },
  })
  try {
    await flushPromises()
    expect(get).toHaveBeenCalledWith('/analytics/budget-history', { params: { convert_to: 'USD' } })
    expect(view.text()).toContain('+USD 20.00 · +10%')
    expect(view.text()).toContain('+USD 20.00 · +20%')
    await view.get('[aria-label="Show changes for Transport"]').trigger('click')
    const rows = view.findAll('li')
    expect(rows).toHaveLength(2)
    expect(rows[0]!.text()).toContain('−USD 30.00 · −20%')
    expect(rows[0]!.text()).toContain('Total USD 250.00 → USD 220.00')
    expect(rows[1]!.text()).toContain('+USD 50.00 · +50%')
    get.mockResolvedValueOnce({ data: { ...history, changes: [], by_category: [] } })
    await view.setProps({ items: [] })
    await flushPromises()
    expect(view.text()).toContain('No budget changes yet')
    expect(view.findAll('li')).toHaveLength(0)
  } finally {
    view.unmount()
  }
})
