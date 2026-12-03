export interface ReconciliationAccount {
  account_id: number
  label: string
  currency: string
  track_balance: boolean
  previous_date: string | null
  previous_amount: number | null
  previous_amount_text: string | null
  last_recorded_date: string | null
  last_recorded_amount: number | null
  amount: number | null
  amount_text: string | null
  delta: number | null
}

export interface Reconciliation {
  date: string
  previous_date: string | null
  accounts: ReconciliationAccount[]
  income_by_currency: Record<string, number>
  tracked_count: number
  recorded_count: number
  comparable_count: number
  estimated_spending: number | null
  reporting_currency: string | null
}

export interface ReconciliationInput {
  account_id: number
  amount: string
  expected_amount: string | null
}

export interface ReconciliationReview {
  date?: string
  from?: string
  currency?: string
}

export interface ReconciliationDraft {
  date: string
  accountId?: number
  returnTo?: ReconciliationReview
}
