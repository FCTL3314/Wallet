import { flushPromises, mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import type { TagPlan } from '../api/analytics'
import BudgetTagTotals from './BudgetTagTotals.vue'

const categories = [
  { id: 1, name: 'Rent', budgeted_amount: 400, currency_code: 'EUR', tags: ['Straße', 'Work'] },
  { id: 2, name: 'Parking', budgeted_amount: 18, currency_code: 'USD', tags: ['STRASSE'] },
  { id: 3, name: 'Phone', budgeted_amount: 5, currency_code: 'USD', tags: [] },
  { id: 4, name: 'Internet', budgeted_amount: 12, currency_code: 'EUR', tags: [] },
]
function group(tag: string | null, ids: number[]): TagPlan {
  return { tag, count: ids.length, category_ids: ids, total: 25, totals: { USD: 25 }, unassigned_amount: 0, missing_rates: [] }
}
const groups = [group('Straße', [1, 2]), group('Work', [1]), group(null, [3, 4])]

describe('Budget tag details', () => {
  it('reveals only the members of each group with their original amounts and currencies', () => {
    const view = mount(BudgetTagTotals, { props: { categories, groups, currency: 'USD', assignTag: vi.fn() } })
    const details = view.findAll('details')
    expect(details).toHaveLength(3)
    expect(details[0]!.element.open).toBe(false)
    details[0]!.get('summary').element.click()
    expect(details[0]!.element.open).toBe(true)
    expect(details[0]!.text()).toContain('EUR 400.00')
    expect(details[0]!.text()).toContain('USD 18.00')
    expect(details[0]!.text()).not.toContain('Phone')
    expect(details[1]!.text()).toContain('Rent')
    expect(details[1]!.text()).not.toContain('Parking')
  })

  it('retains the selection on error, retries once, and reports success after groups refresh', async () => {
    const assignTag = vi.fn().mockRejectedValueOnce({ response: { data: { code: 'test', message: 'Try again' } } })
      .mockResolvedValueOnce(undefined)
    const view = mount(BudgetTagTotals, { props: { categories, groups, currency: 'USD', assignTag } })
    const detail = view.findAll('details')[2]!
    detail.get('summary').element.click()
    for (const checkbox of detail.findAll('input[type="checkbox"]')) await checkbox.setValue(true)
    await detail.get('input[type="text"]').setValue(' home ')
    await detail.get('form').trigger('submit')
    await flushPromises()
    expect(view.get('[role="alert"]').text()).toContain('Try again')
    expect(assignTag).toHaveBeenCalledWith([3, 4], 'home')
    await detail.get('form').trigger('submit')
    await flushPromises()
    expect(assignTag).toHaveBeenCalledTimes(2)
    await view.setProps({ groups: [groups[0]!, groups[1]!, group('home', [3, 4])] })
    expect(view.find('form').exists()).toBe(false)
    expect(view.get('[role="status"]').text()).toContain('home')
    expect(view.findAll('details')[2]!.text()).toContain('Internet')
  })

  it('drops categories that left the untagged group while they were selected', async () => {
    const assignTag = vi.fn()
    const view = mount(BudgetTagTotals, { props: { categories, groups, currency: 'USD', assignTag } })
    const form = view.get('form')
    for (const checkbox of view.findAll('input[type="checkbox"]')) await checkbox.setValue(true)
    await view.setProps({ groups: [group(null, [4])] })
    await form.get('input[type="text"]').setValue('Home')
    await form.trigger('submit')
    expect(assignTag).toHaveBeenCalledWith([4], 'Home')
  })
})
