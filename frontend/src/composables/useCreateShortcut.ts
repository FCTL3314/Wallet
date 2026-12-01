import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

export function useCreateShortcut(ready: () => boolean, open: () => void) {
  const route = useRoute()
  const router = useRouter()
  const path = route.path
  watch([() => route.query.create, ready], ([create, loaded]) => {
    if (route.path !== path || !loaded || create !== '1') return
    const query = { ...route.query }
    delete query.create
    router.replace({ path, query })
    open()
  }, { immediate: true })
}
