import { describe, expect, it } from 'vitest'
import { recentIncomePairs } from './recentIncomePairs'

describe('recent income pairs', () => {
  it('keeps the first three distinct source and account combinations in recency order', () => {
    const bank = { income_source_id: 1, storage_account_id: 10 }
    const otherAccount = { income_source_id: 1, storage_account_id: 11 }
    const noSource = { income_source_id: null, storage_account_id: 10 }
    expect(recentIncomePairs([bank, bank, otherAccount, noSource, { income_source_id: 2, storage_account_id: 10 }]))
      .toEqual([bank, otherAccount, noSource])
  })
})
