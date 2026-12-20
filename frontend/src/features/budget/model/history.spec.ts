import { expect, it } from 'vitest'
import type { BudgetHistory } from '../../../types/budget'
import { budgetDifference, historyCategories, historyParams, historyRows, historySummary } from './history'

const before = { amount: 125, currency_code: 'EUR' }
const after = { amount: 100, currency_code: 'EUR' }
const category = { category_id: 1, category_name: 'Food', before, after, currency: 'EUR', delta: -25, pct: -20 }
const removed = { ...category, category_id: 2, after: null, delta: -125, pct: -100 }
const totals = { total: null, totals: { EUR: 250 }, missing_rates: ['EUR'], unassigned_amount: 0 }
const history: BudgetHistory = {
  started_at: '2026-03-01T10:00:00Z', as_of: '2026-04-03', currency: 'USD', stale_rates: [],
  before: totals, after: { ...totals, totals: { EUR: 100 } }, delta: null, pct: null,
  by_category: [category, removed],
  changes: [
    { ...removed, id: 4, changed_at: '2026-03-02T13:00:00Z', plan_before: null, plan_after: null },
    { ...category, id: 3, changed_at: '2026-03-01T10:00:00Z', plan_before: null, plan_after: null },
  ],
}
const items = [{ id: 1, name: 'Groceries', tags: [], budgeted_amount: 100, currency_code: 'EUR' }]

it('includes the entire final local day, even across a month boundary', () => {
  expect(historyParams('EUR', '2026-03-01', '2026-03-31')).toEqual({
    convert_to: 'EUR',
    since: new Date(2026, 2, 1).toISOString(),
    until: new Date(2026, 3, 1).toISOString(),
  })
  expect(historyParams(null)).toEqual({})
})

it('keeps historical labels separate from renamed and removed categories with the same name', () => {
  expect(historyCategories(history.by_category, items)).toEqual([
    { id: 2, name: 'Food', removed: true },
    { id: 1, name: 'Groceries', removed: false },
  ])
  expect(historyRows(history, items, false, 1)[0]).toMatchObject({
    name: 'Groceries', before: 'EUR 125.00', after: 'EUR 100.00', text: '−EUR 25.00 · −20%',
  })
  const rows = historyRows(history, items, true, 1)
  expect(rows).toHaveLength(1)
  expect(rows[0]).toMatchObject({ name: 'Food', plan: null })
  expect(historyRows(history, items, true, 2)[0]?.detail).toContain('Removed')
})

it('retains native amounts without comparing incompatible currencies', () => {
  expect(historySummary(history)).toMatchObject({
    before: 'EUR 250.00', after: 'EUR 100.00', text: 'Unavailable', missing: 'EUR',
  })
})

it('does not report a percentage for a zero starting amount', () => {
  expect(budgetDifference({ delta: 0.00000001, pct: null, currency: 'BTC' })).toEqual({
    text: '+BTC 0.00000001', tone: 'chip--expense',
  })
  expect(budgetDifference({ delta: 0, pct: 0, currency: 'EUR' }).text).toBe('No change')
})
