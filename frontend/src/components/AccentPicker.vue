<script setup lang="ts">
import { storeToRefs } from 'pinia'
import { PhCheck } from '@phosphor-icons/vue'
import {
  ACCENT_PRESETS,
  accentSwatchColor,
  useThemeStore,
} from '../stores/theme'

const themeStore = useThemeStore()
const { mode, hue } = storeToRefs(themeStore)
</script>

<template>
  <div class="accent-picker" role="group" aria-label="Accent color">
    <button
      v-for="preset in ACCENT_PRESETS"
      :key="preset.key"
      type="button"
      class="accent-swatch"
      :class="{ 'accent-swatch--active': hue === preset.hue }"
      :style="{ backgroundColor: accentSwatchColor(preset.hue, mode) }"
      :title="preset.label"
      :aria-label="preset.label"
      :aria-pressed="hue === preset.hue"
      @click="themeStore.setHue(preset.hue)"
    >
      <PhCheck v-if="hue === preset.hue" :size="16" weight="bold" aria-hidden="true" />
    </button>
  </div>
</template>

<style scoped>
.accent-picker {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 8px;
}
.accent-swatch {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  border: 1px solid var(--glass-edge);
  background-image: var(--glass-sheen);
  color: var(--surface);
  cursor: pointer;
  padding: 0;
  position: relative;
  transition: transform var(--t-fast) var(--ease), box-shadow var(--t-fast) var(--ease);
}
@media (hover: hover) {
  .accent-swatch:hover { transform: scale(1.08); }
}
.accent-swatch--active {
  box-shadow: 0 0 0 2px var(--surface), 0 0 0 3px var(--accent-ink);
}
.accent-swatch:focus-visible {
  outline: 2px solid var(--ink);
  outline-offset: 3px;
}
</style>
