<script setup lang="ts">
import { computed, watch } from 'vue'
import { transactionsApi } from '../api/transactions'
import { useAsync } from '../composables/useAsync'
import { recentIncomePairs, type IncomePair } from '../features/income/model/recentIncomePairs'
import { useReferencesStore } from '../stores/references'
import { localDateStr } from '../utils/format'
import BaseButton from './BaseButton.vue'

export interface IncomePairSelection extends IncomePair {
  lastAmount?: number
}

const props = defineProps<{ accountId?: number; sourceId?: number }>()
const emit = defineEmits<{ select: [pair: IncomePairSelection] }>()
const refs = useReferencesStore()
const { data, error, execute } = useAsync(async () => (await transactionsApi.list({
  type: 'income',
  storage_account_id: props.accountId,
  income_source_id: props.sourceId,
  date_to: localDateStr(),
  sort_by: 'date',
  sort_order: 'desc',
  limit: 20,
})).data)

watch(() => [props.accountId, props.sourceId], execute, { immediate: true })

const shortcuts = computed(() => {
  const entries = data.value ?? []
  return recentIncomePairs(entries).map(pair => {
    const match = entries.find(
      item => item.storage_account_id === pair.storage_account_id && item.income_source_id === pair.income_source_id,
    )
    return {
      pair: { ...pair, lastAmount: match?.amount },
      source: pair.income_source_id === null ? 'No source' : refs.incomeSourceById(pair.income_source_id)?.name ?? 'Source',
      account: refs.storageAccountLabelById(pair.storage_account_id),
    }
  })
})
</script>

<template>
  <div v-if="shortcuts.length || error" class="form-group">
    <p class="label recent-label">Recent shortcuts</p>
    <div v-if="error" class="row">
      <span class="muted">Could not load recent income.</span>
      <BaseButton size="sm" @click="execute">Retry</BaseButton>
    </div>
    <div v-else class="recent-pairs" role="group" aria-label="Recent income shortcuts">
      <BaseButton
        v-for="shortcut in shortcuts"
        :key="`${shortcut.pair.storage_account_id}-${shortcut.pair.income_source_id}`"
        size="sm"
        class="recent-pair"
        @click="emit('select', shortcut.pair)"
      >{{ shortcut.source }} → {{ shortcut.account }}</BaseButton>
    </div>
  </div>
</template>

<style scoped>
.recent-label { margin-bottom: 6px; }
.recent-pairs { display: flex; flex-wrap: wrap; gap: 6px; }
.recent-pair { max-width: 100%; white-space: normal; overflow-wrap: anywhere; text-align: left; }
</style>
