<script setup lang="ts">
import { computed } from 'vue'
import BaseCard from './BaseCard.vue'
import { formattedPlan } from '../features/budget/model/plan'
import type { TagPlan } from '../api/analytics'

const props = defineProps<{ groups: TagPlan[]; currency: string | null; categories: number }>()
const rows = computed(() => props.groups.map(group => ({
  ...group,
  amount: formattedPlan(group, props.currency),
})))
const overlaps = computed(() => props.groups.reduce((sum, group) => sum + group.count, 0) > props.categories)
</script>

<template>
  <BaseCard title="Monthly plan by tag">
    <ul class="tag-totals">
      <li v-for="group in rows" :key="group.tag ?? ''">
        <span>{{ group.tag ?? 'Untagged' }} <small class="muted">({{ group.count }})</small></span>
        <span class="num">{{ group.amount }}</span>
      </li>
    </ul>
    <p v-if="overlaps" class="muted">A category with several tags counts toward each tag and once in the monthly budget.</p>
  </BaseCard>
</template>

<style scoped>
.tag-totals { list-style: none; padding: 0; margin: 0; }
.tag-totals li { display: flex; justify-content: space-between; gap: 16px; padding: 8px 0; overflow-wrap: anywhere; }
.tag-totals li + li { border-top: 1px solid var(--hairline); }
.tag-totals .num { text-align: right; }
p { margin: 12px 0 0; }
</style>
