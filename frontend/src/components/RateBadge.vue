<script setup lang="ts">
import { computed } from 'vue'
import { PhCaretRight, PhCheck, PhInfo } from '@phosphor-icons/vue'
import { rateAgeDays } from '../features/analytics/model/rateCoverage'
import { fmtDate } from '../utils/format'

const props = defineProps<{
  asOf: string | null
  stale: boolean
}>()

const days = computed(() => rateAgeDays(props.asOf))

</script>

<template>
  <button type="button" class="rate-badge" :class="{ 'rate-badge--stale': stale }" aria-haspopup="dialog" title="View latest exchange rates">
    <PhInfo v-if="stale" :size="13" weight="bold" />
    <PhCheck v-else :size="13" weight="bold" />
    <span v-if="asOf">Latest rate · {{ fmtDate(asOf) }}<template v-if="days !== null && days > 0"> · {{ days }}d old</template></span>
    <span v-else>View exchange rates</span>
    <PhCaretRight :size="12" weight="bold" aria-hidden="true"/>
  </button>
</template>
