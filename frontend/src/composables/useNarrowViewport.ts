import { onBeforeUnmount, onMounted, ref } from 'vue'

const NARROW_QUERY = '(max-width: 640px)'

export function useNarrowViewport(query: string = NARROW_QUERY) {
  const isNarrow = ref(false)
  let mediaQuery: MediaQueryList | null = null

  function sync(event: MediaQueryList | MediaQueryListEvent) {
    isNarrow.value = event.matches
  }

  onMounted(() => {
    mediaQuery = window.matchMedia(query)
    sync(mediaQuery)
    mediaQuery.addEventListener('change', sync)
  })

  onBeforeUnmount(() => {
    mediaQuery?.removeEventListener('change', sync)
    mediaQuery = null
  })

  return { isNarrow }
}
