import { computed, ref } from 'vue'
import { useAsync } from './useAsync'
import { analyticsApi } from '../api/analytics'
import { localDateStr } from '../utils/format'

export function useDateRange(defaultPreset: string = 'YTD') {
  const today = new Date()
  const currentYear = today.getFullYear()

  const dateFrom = ref(
    defaultPreset === 'All' ? '2000-01-01' : `${currentYear}-01-01`,
  )
  const dateTo = ref(localDateStr(today))
  const activePreset = ref(defaultPreset)
  const allRange = ref<{ from: string; to: string } | null>(null)

  const { data, execute } = useAsync(async () => (await analyticsApi.dateRange()).data)

  async function initRange() {
    await execute()
    if (!data.value) return
    const { min_date, max_date } = data.value
    allRange.value = min_date && max_date ? { from: min_date, to: max_date } : null
    if (activePreset.value === 'All') {
      dateFrom.value = allRange.value?.from ?? '2000-01-01'
      dateTo.value = allRange.value?.to ?? localDateStr()
    }
  }

  return {
    dateFrom,
    dateTo,
    activePreset,
    allRange,
    initRange,
    rangeLoaded: computed(() => data.value !== null),
  }
}
