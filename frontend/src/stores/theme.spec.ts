import { createPinia, setActivePinia } from 'pinia'
import { nextTick } from 'vue'
import { afterEach, expect, it, vi } from 'vitest'
import { useThemeStore } from './theme'

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

it('follows device transparency in Auto and persists an independent override', async () => {
  const transparency = Object.assign(new EventTarget(), { matches: true })
  const colorScheme = Object.assign(new EventTarget(), { matches: false })
  vi.stubGlobal('matchMedia', (query: string) => query.includes('reduced-transparency') ? transparency : colorScheme)
  setActivePinia(createPinia())
  const theme = useThemeStore()
  theme.init()
  const root = document.documentElement
  expect(root.dataset.surfaces).toBe('solid')

  theme.setSurfacePreference('glass')
  theme.setMode('dark')
  theme.setHue(285)
  await nextTick()
  expect(root.dataset.surfaces).toBe('glass')
  expect(localStorage.getItem('surface-preference')).toBe('glass')
  theme.$dispose()

  setActivePinia(createPinia())
  const restored = useThemeStore()
  restored.init()
  expect(restored.surfacePreference).toBe('glass')
  restored.setSurfacePreference('auto')
  await nextTick()
  expect(root.dataset.surfaces).toBe('solid')
  transparency.matches = false
  transparency.dispatchEvent(Object.assign(new Event('change'), { matches: false }))
  await nextTick()
  expect(root.dataset.surfaces).toBe('glass')
  expect(root.dataset.theme).toBe('dark')
  expect(restored.hue).toBe(285)
})
