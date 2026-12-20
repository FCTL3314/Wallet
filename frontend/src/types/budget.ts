import type { PlanTotals } from '../api/analytics'

export interface BudgetHistoryParams {
  convert_to?: string
  since?: string
  until?: string
}

export interface BudgetValue {
  amount: number
  currency_code: string | null
}

export interface BudgetDifference {
  currency: string | null
  delta: number | null
  pct: number | null
}

export interface BudgetCategoryChange extends BudgetDifference {
  category_id: number
  category_name: string
  before: BudgetValue | null
  after: BudgetValue | null
}

export interface BudgetChange extends BudgetCategoryChange {
  id: number
  changed_at: string
  plan_before: number | null
  plan_after: number | null
}

export interface BudgetHistory extends BudgetDifference {
  as_of: string
  started_at: string | null
  stale_rates: string[]
  before: PlanTotals
  after: PlanTotals
  by_category: BudgetCategoryChange[]
  changes: BudgetChange[]
}
