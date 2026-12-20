import type { ExpenseTemplateItem } from '../../../api/analytics'
import type {
  BudgetCategoryChange,
  BudgetDifference,
  BudgetHistory,
  BudgetHistoryParams,
  BudgetValue,
} from '../../../types/budget'
import { fmtDateTime, fmtMoney, fmtPreciseMoney, parseDate } from '../../../utils/format'
import { formattedPlan } from './plan'

export function historyParams(currency: string | null, from?: string, to?: string): BudgetHistoryParams {
  const params: BudgetHistoryParams = { convert_to: currency || undefined }
  if (from && to) {
    const end = parseDate(to)
    end.setDate(end.getDate() + 1)
    params.since = parseDate(from).toISOString()
    params.until = end.toISOString()
  }
  return params
}

function percentage(pct: number) {
  const value = Math.abs(pct)
  if (value < 0.1) return '<0.1%'
  return `${pct < 0 ? '−' : '+'}${Number(value.toFixed(1))}%`
}

export function budgetDifference({ delta, currency, pct }: BudgetDifference, converted = false) {
  if (delta === null) return { text: 'Unavailable', tone: '' }
  if (delta === 0) return { text: 'No change', tone: '' }
  const money = converted ? fmtMoney : fmtPreciseMoney
  const amount = money(Math.abs(delta), currency)
  const fraction = pct === null ? '' : ` · ${percentage(pct)}`
  return {
    text: `${delta < 0 ? '−' : '+'}${amount}${fraction}`,
    tone: delta < 0 ? 'chip--income' : 'chip--expense',
  }
}

function valueLabel(value: BudgetValue | null) {
  return value ? fmtPreciseMoney(value.amount, value.currency_code ?? 'Currency unset') : '—'
}

function changeLabel(change: BudgetCategoryChange) {
  if (!change.before && !change.after) return 'Added and removed'
  if (!change.before) return 'Added'
  if (!change.after) return 'Removed'
  return ''
}

export function historyCategories(changes: BudgetCategoryChange[], items: readonly ExpenseTemplateItem[]) {
  const names = new Map(items.map(item => [item.id, item.name]))
  return changes.map(change => ({
    id: change.category_id,
    name: names.get(change.category_id) ?? change.category_name,
    removed: !names.has(change.category_id),
  })).sort((a, b) => a.name.localeCompare(b.name) || a.id - b.id)
}

function rowValues(entry: BudgetCategoryChange, detail: string) {
  const converted = !!entry.before && !!entry.after && entry.before.currency_code !== entry.after.currency_code
  return {
    categoryId: entry.category_id,
    detail: [changeLabel(entry), detail].filter(Boolean).join(' · '),
    before: valueLabel(entry.before),
    after: valueLabel(entry.after),
    ...budgetDifference(entry, converted),
  }
}

export function historyRows(
  history: BudgetHistory,
  items: readonly ExpenseTemplateItem[],
  timeline: boolean,
  category: number | null,
) {
  const matches = (entry: BudgetCategoryChange) => category === null || entry.category_id === category
  if (timeline) {
    return history.changes.filter(matches).map(event => {
      const money = event.plan_before !== null && event.plan_after !== null &&
        Math.abs(event.plan_before - event.plan_after) < 0.01 ? fmtPreciseMoney : fmtMoney
      return {
        key: event.id,
        name: event.category_name,
        plan: event.plan_before !== null && event.plan_after !== null
          ? `${money(event.plan_before, history.currency)} → ${money(event.plan_after, history.currency)}`
          : null,
        ...rowValues(event, fmtDateTime(event.changed_at)),
      }
    })
  }

  const names = new Map(items.map(item => [item.id, item.name]))
  const counts = new Map<number, number>()
  for (const change of history.changes) {
    counts.set(change.category_id, (counts.get(change.category_id) ?? 0) + 1)
  }
  return history.by_category.filter(matches).map(entry => {
    const count = counts.get(entry.category_id)
    return {
      key: entry.category_id,
      name: names.get(entry.category_id) ?? entry.category_name,
      plan: null,
      ...rowValues(entry, `${count} ${count === 1 ? 'change' : 'changes'}`),
    }
  })
}

export function historySummary(history: BudgetHistory) {
  const missing = new Set([...history.before.missing_rates, ...history.after.missing_rates])
  const unassigned = history.before.unassigned_amount || history.after.unassigned_amount
  const currency = history.delta === null ? null : history.currency
  const precise = history.delta !== null && history.delta !== 0 && Math.abs(history.delta) < 0.01
  return {
    before: precise && history.before.total !== null ? fmtPreciseMoney(history.before.total, currency) : formattedPlan(history.before, currency),
    after: precise && history.after.total !== null ? fmtPreciseMoney(history.after.total, currency) : formattedPlan(history.after, currency),
    ...budgetDifference(history, true),
    missing: Array.from(missing).join(', '),
    unassigned,
  }
}
