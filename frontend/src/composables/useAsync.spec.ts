import { describe, expect, it } from 'vitest'
import { useAsync } from './useAsync'

function pending() {
  let resolve!: (value: string) => void
  let reject!: () => void
  const promise = new Promise<string>((ok, fail) => {
    resolve = ok
    reject = fail
  })
  return { promise, resolve, reject }
}

describe('useAsync', () => {
  it('keeps the active currency result when a previous request arrives last', async () => {
    const usd = pending()
    const eur = pending()
    let source = usd
    const request = useAsync(() => source.promise)
    const first = request.execute()
    source = eur
    const second = request.execute()
    eur.resolve('EUR')
    await second
    usd.resolve('USD')
    await first
    expect(request.data.value).toBe('EUR')
    expect(request.loading.value).toBe(false)
  })

  it('keeps loading when a superseded request fails', async () => {
    const old = pending()
    const active = pending()
    let source = old
    const request = useAsync(() => source.promise)
    const first = request.execute()
    source = active
    const second = request.execute()
    old.reject()
    await first
    expect(request.error.value).toBeNull()
    expect(request.loading.value).toBe(true)
    active.resolve('current')
    await second
    expect(request.data.value).toBe('current')
  })
})
