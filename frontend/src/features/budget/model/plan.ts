import type { PlanTotals } from '../../../api/analytics'
import { fmtMoney } from '../../../utils/format'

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
