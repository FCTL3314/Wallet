import type { ExpenseTemplateItem, PlanTotals } from '../../../api/analytics'
import { fmtMoney } from '../../../utils/format'

type CategoryDraft = Omit<ExpenseTemplateItem, 'id'>

export function categoryChanges(original: CategoryDraft, draft: CategoryDraft): Partial<CategoryDraft> {
  const changes: Partial<CategoryDraft> = {}
  if (draft.name !== original.name) changes.name = draft.name
  if (draft.budgeted_amount !== original.budgeted_amount) changes.budgeted_amount = draft.budgeted_amount
  if (draft.currency_code !== original.currency_code) changes.currency_code = draft.currency_code
  if (draft.tags.length !== original.tags.length || draft.tags.some((tag, index) => tag !== original.tags[index])) {
    changes.tags = draft.tags
  }
  return changes
}

export function nativePlanAmounts(plan: PlanTotals, months = 1): string[] {
  const values = Object.entries(plan.totals)
    .sort(([first], [second]) => first.localeCompare(second))
    .map(([code, amount]) => fmtMoney(amount * months, code))
  if (plan.unassigned_amount) values.push(`${fmtMoney(plan.unassigned_amount * months)} (currency unset)`)
  return values
}

export function formattedPlan(plan: PlanTotals, currency: string | null, months = 1): string {
  if (plan.total !== null && currency) return fmtMoney(plan.total * months, currency)
  return nativePlanAmounts(plan, months).join(' + ') || '—'
}
