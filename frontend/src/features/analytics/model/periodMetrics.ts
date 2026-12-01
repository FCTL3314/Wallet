import type { SummaryEntry } from '../../../api/analytics'

type PeriodAmounts = Pick<SummaryEntry,
  'income' | 'profit' | 'derived_expense' | 'is_measured' | 'balance_change' | 'conversion_missing'
> & { income_by_currency?: Record<string, number> }

export function periodMetrics(row: PeriodAmounts, hasIncome?: boolean) {
  const missing = row.conversion_missing ?? []
  const priced = (amounts: Record<string, number>) => missing.every(code => !amounts[code])
  const incomePriced = row.income_by_currency
    ? priced(row.income_by_currency)
    : !missing.length || (hasIncome === false && row.income === 0)
  const profitPriced = row.is_measured && priced(row.balance_change)

  return {
    income: incomePriced ? row.income : null,
    profit: profitPriced ? row.profit : null,
    expense: incomePriced && profitPriced ? row.derived_expense : null,
  }
}

export function summaryMetrics(periods: SummaryEntry[], sources: ReadonlyMap<string, Record<string, number>>) {
  let measured = false
  let incomeComplete = true
  let profitComplete = true

  return periods.map(row => {
    const metrics = periodMetrics(row, sources.has(row.period))
    if (row.is_measured) {
      measured = true
      incomeComplete &&= metrics.income !== null
      profitComplete &&= metrics.profit !== null
    }

    return {
      ...row,
      metrics,
      avgIncome: measured && incomeComplete ? row.avg_income : null,
      avgProfit: measured && profitComplete ? row.avg_profit : null,
      avgExpense: measured && incomeComplete && profitComplete ? row.avg_expense : null,
    }
  })
}
