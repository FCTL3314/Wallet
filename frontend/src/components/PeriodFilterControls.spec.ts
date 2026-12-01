import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import PeriodFilterControls from './PeriodFilterControls.vue'

const props = { dateFrom: '2026-01-01', dateTo: '2026-01-31', activePreset: 'custom' }

describe('period filters', () => {
  it('offers grouping on analytics pages and hides it on the income ledger', async () => {
    const view = mount(PeriodFilterControls, { props })
    expect(view.find('.group-select').exists()).toBe(false)
    await view.setProps({ groupBy: 'month' })
    await view.get('.group-select button:nth-child(2)').trigger('click')
    expect(view.emitted('select-group')).toEqual([['quarter']])
  })

  it('holds an inverted draft locally until both endpoints make a valid range', async () => {
    const view = mount(PeriodFilterControls, { props })
    await view.get('[aria-label="From date"]').setValue('2026-02-01')
    expect(view.get('[role="status"]').text()).toContain('end date')
    expect(view.emitted('change-range')).toBeUndefined()
    await view.get('[aria-label="To date"]').setValue('2026-02-28')
    expect(view.emitted('change-range')).toEqual([['2026-02-01', '2026-02-28']])
  })
})
