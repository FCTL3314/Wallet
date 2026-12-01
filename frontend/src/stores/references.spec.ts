import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { useAuthStore } from './auth'
import { useReferencesStore } from './references'

const get = vi.hoisted(() => vi.fn())
vi.mock('../api/client', () => ({ default: { get } }))

function user(id: number) {
  return {
    id,
    email: `user${id}@example.com`,
    created_at: '2026-01-01',
    base_currency_code: null,
    onboarding_completed: true,
  }
}

describe('reference data across sessions', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    get.mockReset()
  })

  it('clears all cached lists on session expiry and keeps them empty if the next load fails', async () => {
    const auth = useAuthStore()
    const refs = useReferencesStore()
    auth.user = user(1)
    get.mockResolvedValue({ data: [{ id: 1 }] })
    await refs.fetchAll()
    expect(refs.loaded).toBe(true)

    auth.user = null
    expect(refs.loaded).toBe(false)
    expect([refs.currencies, refs.storageLocations, refs.storageAccounts, refs.incomeSources]).toEqual([[], [], [], []])

    auth.user = user(2)
    get.mockRejectedValue(new Error('Offline'))
    await refs.fetchAll()
    expect(refs.error).toBeTruthy()
    expect(refs.storageAccounts).toEqual([])
  })

  it('ignores a previous account response arriving after the new account is loaded', async () => {
    const auth = useAuthStore()
    const refs = useReferencesStore()
    auth.user = user(1)
    let finish!: (result: { data: { id: number }[] }) => void
    get.mockReturnValue(new Promise(resolve => { finish = resolve }))
    const oldRequest = refs.fetchAll()

    auth.user = user(2)
    get.mockResolvedValue({ data: [{ id: 2 }] })
    await refs.fetchAll()
    finish({ data: [{ id: 1 }] })
    await oldRequest

    expect(refs.loaded).toBe(true)
    expect(refs.storageAccounts).toEqual([{ id: 2 }])
    expect(refs.error).toBeNull()
  })
})
