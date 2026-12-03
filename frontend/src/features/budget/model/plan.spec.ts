import { expect, it } from 'vitest'
import { categoryChanges } from './plan'

it('sends only edited fields so a concurrently assigned tag survives an amount change', () => {
  const original = { name: 'Rent', budgeted_amount: 200, currency_code: 'EUR', tags: [] }
  expect(categoryChanges(original, { ...original, budgeted_amount: 250 })).toEqual({ budgeted_amount: 250 })
  expect(categoryChanges({ ...original, tags: ['Home'] }, original)).toEqual({ tags: [] })
})
