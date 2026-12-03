import type { Reconciliation, ReconciliationAccount, ReconciliationInput } from '../../../types/reconciliation'

export interface BalanceDraft {
  value: string
  expected: string | null
}

export function eligibleAccounts(accounts: ReconciliationAccount[], preferred?: number) {
  const eligible = accounts.filter(account => account.track_balance || account.amount !== null)
  return eligible.sort((a, b) => Number(b.account_id === preferred) - Number(a.account_id === preferred))
}

export function missingMeasurementDates(report: Reconciliation, account: ReconciliationAccount): string[] {
  if (!account.track_balance) return []
  const dates: string[] = []
  if (account.amount === null) dates.push(report.date)
  if (report.previous_date && account.previous_date !== report.previous_date) dates.push(report.previous_date)
  return dates
}

export function reconciliationChanges(
  accounts: ReconciliationAccount[],
  drafts: Record<number, BalanceDraft>,
): ReconciliationInput[] {
  return accounts.flatMap(account => {
    const draft = drafts[account.account_id]
    if (!draft || !draft.value.trim()) return []
    const amount = draft.value.trim()
    if (!Number.isFinite(Number(amount)) || amount === draft.expected) return []
    return [{ account_id: account.account_id, amount, expected_amount: draft.expected }]
  })
}
