<script setup lang="ts">
import { computed } from 'vue'
import { PhCheck, PhInfo } from '@phosphor-icons/vue'
import { rateAgeDays } from '../features/analytics/model/rateCoverage'

const props = defineProps<{
  asOf: string | null
  stale: boolean
}>()

const days = computed(() => rateAgeDays(props.asOf))

</script>

<template>
  <span class="rate-badge" :class="{ 'rate-badge--stale': stale }" title="Latest available exchange-rate update">
    <PhInfo v-if="stale" :size="13" weight="bold" />
    <PhCheck v-else :size="13" weight="bold" />
    <span v-if="asOf">Latest rate · {{ asOf }}<template v-if="days !== null && days > 0"> · {{ days }}d old</template></span>
    <span v-else>Rates · n/a</span>
  </span>
</template>
