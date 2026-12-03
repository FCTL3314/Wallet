import type { Transaction } from '../../../api/transactions'

export type IncomePair = Pick<Transaction, 'income_source_id' | 'storage_account_id'>

export function recentIncomePairs(entries: readonly IncomePair[]): IncomePair[] {
  const pairs: IncomePair[] = []
  for (const { income_source_id, storage_account_id } of entries) {
    if (pairs.some(pair => pair.income_source_id === income_source_id && pair.storage_account_id === storage_account_id)) continue
    pairs.push({ income_source_id, storage_account_id })
    if (pairs.length === 3) break
  }
  return pairs
}
