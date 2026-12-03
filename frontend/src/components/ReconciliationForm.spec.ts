import { flushPromises, mount } from '@vue/test-utils'
import { expect, it, vi } from 'vitest'
import ReconciliationForm from './ReconciliationForm.vue'
import type { Reconciliation, ReconciliationAccount } from '../types/reconciliation'

const api = vi.hoisted(() => ({ reconciliation: vi.fn(), reconcile: vi.fn() }))
vi.mock('../api/balanceSnapshots', () => ({ balanceSnapshotsApi: api }))

function review(date: string, previous: string, previousAmount: number): Reconciliation {
  const account: ReconciliationAccount = {
    account_id: 1, currency: 'USD', label: 'Bank USD', track_balance: true, delta: null,
    previous_date: previous, previous_amount: previousAmount, previous_amount_text: previousAmount.toFixed(2), amount: null, amount_text: null,
    last_recorded_date: previous, last_recorded_amount: previousAmount,
  }
  return {
    date, previous_date: previous, accounts: [account, { ...account, account_id: 2, label: 'Cash USD' }],
    income_by_currency: {}, comparable_count: 0, tracked_count: 2, recorded_count: 0,
    estimated_spending: null, reporting_currency: 'USD',
  }
}

it('loads the chosen date before offering the previous amount and saves only explicitly confirmed rows', async () => {
  const december = review('2026-12-03', '2026-12-01', 900)
  const may = review('2026-05-04', '2026-04-30', 0)
  api.reconciliation.mockImplementation(async (date: string) => ({ data: date === may.date ? may : december }))
  api.reconcile.mockResolvedValue({ data: may })
  const form = mount(ReconciliationForm, {
    props: { initialDate: december.date },
    global: { stubs: { teleport: true } },
  })
  try {
    await flushPromises()
    expect(form.text()).toContain('900.00')
    await form.get('#reconciliation-date').setValue(may.date)
    await flushPromises()
    expect(form.text()).not.toContain('900.00')
    const button = form.findAll('button').find(element => element.text() === 'Same balance')
    await button!.trigger('click')
    expect(form.get<HTMLInputElement>('#reconciliation-1').element.value).toBe('0.00')
    await form.get('form').trigger('submit')
    await flushPromises()
    expect(api.reconcile).toHaveBeenCalledWith(may.date, [{ account_id: 1, amount: '0.00', expected_amount: null }])
    expect(form.emitted('saved')).toEqual([[may]])
  } finally {
    form.unmount()
  }
})

it('copies and corrects amounts beyond JavaScript numeric precision using the exact stored values', async () => {
  const exact = '9007199254740993.12345678'
  const updated = '9007199254740993.12345679'
  const report = review('2026-07-01', '2026-06-30', 0)
  Object.assign(report.accounts[0]!, { previous_amount_text: exact, previous_amount: Number(exact) })
  Object.assign(report.accounts[1]!, { amount_text: exact, amount: Number(exact) })
  api.reconciliation.mockResolvedValue({ data: report })
  api.reconcile.mockResolvedValue({ data: report })
  const form = mount(ReconciliationForm, {
    props: { initialDate: report.date },
    global: { stubs: { teleport: true } },
  })
  try {
    await flushPromises()
    expect(form.get<HTMLInputElement>('#reconciliation-2').element.value).toBe(exact)
    await form.get('.previous-balance button').trigger('click')
    await form.get('#reconciliation-2').setValue(updated)
    await form.get('form').trigger('submit')
    expect(api.reconcile).toHaveBeenCalledWith(report.date, [
      { account_id: 1, amount: exact, expected_amount: null },
      { account_id: 2, amount: updated, expected_amount: exact },
    ])
  } finally {
    form.unmount()
  }
})
