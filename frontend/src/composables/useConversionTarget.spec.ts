import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { useAuthStore } from '../stores/auth'
import { useReferencesStore } from '../stores/references'
import { useConversionTarget, usePreferredCurrency } from './useConversionTarget'

const currencies = ['EUR', 'GBP', 'USD'].map((code, id) => ({
  id, code, name: code, symbol: code, is_custom: true, catalog_id: null,
}))

const user = { id: 1, email: 'user@example.com', created_at: '', onboarding_completed: true, base_currency_code: null }

beforeEach(() => {
  setActivePinia(createPinia())
  useAuthStore().user = user
})

describe('display currency', () => {
  it('uses a tracked preference, then USD, then the first tracked currency', () => {
    const refs = useReferencesStore()
    const auth = useAuthStore()
    const code = usePreferredCurrency()
    expect(code.value).toBe('')
    refs.currencies = currencies
    expect(code.value).toBe('USD')
    auth.user = { ...user, base_currency_code: 'GBP' }
    expect(code.value).toBe('GBP')
    refs.currencies = currencies.slice(0, 1)
    expect(code.value).toBe('EUR')
  })

  it('keeps the selected dashboard currency across a reference refresh until it becomes unavailable', async () => {
    const refs = useReferencesStore()
    refs.currencies = currencies
    const { convertTo } = useConversionTarget()
    convertTo.value = 'GBP'
    refs.currencies = [...currencies]
    await nextTick()
    expect(convertTo.value).toBe('GBP')
    refs.currencies = currencies.filter(currency => currency.code !== 'GBP')
    await nextTick()
    expect(convertTo.value).toBe('USD')
    refs.currencies = []
    await nextTick()
    expect(convertTo.value).toBe('')
  })
})
