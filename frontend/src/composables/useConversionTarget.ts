import { computed, ref, watch } from 'vue'
import { useAuthStore } from '../stores/auth'
import { useReferencesStore } from '../stores/references'

const FALLBACK_CODE = 'USD'

export function usePreferredCurrency() {
  const refs = useReferencesStore()
  const auth = useAuthStore()
  return computed(() => {
    const preferred = auth.user?.base_currency_code
    if (preferred && refs.currencyByCode(preferred)) return preferred
    if (refs.currencyByCode(FALLBACK_CODE)) return FALLBACK_CODE
    return refs.currencies[0]?.code ?? ''
  })
}

export function useConversionTarget() {
  const preferred = usePreferredCurrency()
  const refs = useReferencesStore()
  const convertTo = ref(preferred.value)
  watch([preferred, () => refs.currencies], ([code], [previous]) => {
    if (code !== previous || !refs.currencyByCode(convertTo.value)) convertTo.value = code
  })
  return { convertTo }
}
