<script setup lang="ts">
import BaseHint from './BaseHint.vue'

defineProps<{
  label: string
  variant?: 'income' | 'expense' | 'profit'
  hint?: string
  flat?: boolean
}>()
</script>

<template>
  <div :class="[!flat && 'card', 'stat-card', variant ? `stat-card--${variant}` : '']">
    <div class="stat-label">
      <span>{{ label }}</span>
      <BaseHint v-if="hint" :text="hint" :label="`About ${label}`" />
    </div>
    <slot />
  </div>
</template>

<style scoped>
.stat-label {
  display: flex;
  align-items: center;
  gap: 5px;
}
</style>
