<script setup lang="ts">
import { storeToRefs } from 'pinia'
import { useThemeStore } from '../stores/theme'

const theme = useThemeStore()
const { surfacePreference } = storeToRefs(theme)
const options = [
  { value: 'auto', label: 'Auto' },
  { value: 'glass', label: 'Glass' },
  { value: 'solid', label: 'Solid' },
] as const
</script>

<template>
  <div class="segmented" role="group" aria-label="Surface style">
    <button
      v-for="option in options"
      :key="option.value"
      type="button"
      :class="{ on: surfacePreference === option.value }"
      :aria-pressed="surfacePreference === option.value"
      @click="theme.setSurfacePreference(option.value)"
    >
      {{ option.label }}
    </button>
  </div>
</template>

<style scoped>
@media (max-width: 640px) {
  .segmented { width: 100%; }
  .segmented button { flex: 1; }
}
</style>
