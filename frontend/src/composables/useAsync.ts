import { ref } from 'vue'
import type { Ref } from 'vue'
import { getErrorMessage } from '../api/errors'

export function useAsync<T>(fn: () => Promise<T>, { keepPreviousData = false } = {}) {
  const data = ref<T | null>(null) as Ref<T | null>
  const loading = ref(false)
  const error = ref<string | null>(null)

  let latestRequest = 0

  async function execute() {
    const request = ++latestRequest
    if (!keepPreviousData) data.value = null
    loading.value = true
    error.value = null
    try {
      const result = await fn()
      if (request === latestRequest) data.value = result
    } catch (e) {
      if (request === latestRequest) {
        data.value = null
        error.value = getErrorMessage(e)
      }
    } finally {
      if (request === latestRequest) loading.value = false
    }
  }

  return { data, loading, error, execute }
}
