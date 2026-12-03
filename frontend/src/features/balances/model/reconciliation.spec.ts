import { describe, expect, it } from 'vitest'
import type { ReconciliationAccount } from '../../../types/reconciliation'
import { eligibleAccounts, reconciliationChanges } from './reconciliation'

function account(account_id: number, amount: number | null, track_balance = true): ReconciliationAccount {
  return {
    account_id, amount, track_balance, label: 'Bank USD', currency: 'USD', delta: null,
    previous_date: null, previous_amount: null, last_recorded_date: null, last_recorded_amount: null,
    previous_amount_text: null, amount_text: amount === null ? null : String(amount),
  }
}

describe('group reconciliation', () => {
  it('only submits entered or changed rows and preserves explicit zero', () => {
    const rows = [account(1, null), account(2, 20), account(3, null), account(4, 10)]
    expect(reconciliationChanges(rows, {
      1: { value: '0', expected: null },
      2: { value: '20', expected: '20' },
      3: { value: '', expected: null },
      4: { value: '-1.00000001', expected: '10' },
    })).toEqual([
      { account_id: 1, amount: '0', expected_amount: null },
      { account_id: 4, amount: '-1.00000001', expected_amount: '10' },
    ])
  })

  it('keeps existing income-only measurements editable and prioritizes the selected account', () => {
    const rows = [account(1, null, false), account(2, 0, false), account(3, null)]
    expect(eligibleAccounts(rows, 3).map(row => row.account_id)).toEqual([3, 2])
  })
})
