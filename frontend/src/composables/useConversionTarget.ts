import { ref, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { useAuthStore } from '../stores/auth'
import { useReferencesStore } from '../stores/references'

const FALLBACK_CODE = 'USD'

export function useConversionTarget() {
  const refs = useReferencesStore()
  const { currencies } = storeToRefs(refs)
  const { user } = storeToRefs(useAuthStore())

  const convertTo = ref('')

  watch(
    currencies,
    () => {
      if (!currencies.value.length) return
      convertTo.value = preferredCode()
    },
    { immediate: true },
  )

  function preferredCode(): string {
    const preferred = user.value?.base_currency_code
    if (preferred && refs.currencyByCode(preferred)) return preferred
    if (refs.currencyByCode(FALLBACK_CODE)) return FALLBACK_CODE
    return currencies.value[0]?.code ?? ''
  }

  return { convertTo }
}
