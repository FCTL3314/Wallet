<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { PhArrowRight, PhCaretRight } from '@phosphor-icons/vue'
import { analyticsApi, type ExpenseTemplateItem } from '../api/analytics'
import { useAsync } from '../composables/useAsync'
import { useDateRange } from '../composables/useDateRange'
import { historyCategories, historyParams, historyRows, historySummary } from '../features/budget/model/history'
import type { BudgetCategoryChange } from '../types/budget'
import { fmtDate, localDateStr } from '../utils/format'
import BaseButton from './BaseButton.vue'
import BaseCard from './BaseCard.vue'
import PeriodFilterBar from './PeriodFilterBar.vue'

const props = defineProps<{ currency: string | null; items: readonly ExpenseTemplateItem[] }>()
const { dateFrom, dateTo, activePreset, allRange } = useDateRange('All')
const timeline = ref(false)
const category = ref<number | null>(null)
const allCategories = ref<BudgetCategoryChange[]>([])
const pageSize = 10
const limit = ref(pageSize)
const params = computed(() => activePreset.value === 'All'
  ? historyParams(props.currency)
  : historyParams(props.currency, dateFrom.value, dateTo.value),
)
const { data, loading, error, execute } = useAsync(async () => (await analyticsApi.budgetHistory(params.value)).data)
const summary = computed(() => data.value && historySummary(data.value))
const categories = computed(() => historyCategories(allCategories.value, props.items))
const rows = computed(() => data.value ? historyRows(data.value, props.items, timeline.value, category.value) : [])
const visibleRows = computed(() => rows.value.slice(0, limit.value))

watch([params, () => props.items], execute, { immediate: true })
watch([category, timeline, params], () => { limit.value = pageSize })
watch(data, history => {
  if (!history) return
  const known = new Map(allCategories.value.map(entry => [entry.category_id, entry]))
  for (const entry of history.by_category) known.set(entry.category_id, entry)
  allCategories.value = [...known.values()]
  if (history.started_at && activePreset.value === 'All') {
    dateFrom.value = localDateStr(new Date(history.started_at))
    allRange.value = { from: dateFrom.value, to: dateTo.value }
  }
})

function showCategory(categoryId: number) {
  category.value = categoryId
  timeline.value = true
}
</script>

<template>
  <BaseCard title="Budget history" class="history">
    <template #actions>
      <span v-if="allRange" class="muted">Tracking since {{ fmtDate(allRange.from) }}</span>
    </template>
    <PeriodFilterBar
      v-model:date-from="dateFrom"
      v-model:date-to="dateTo"
      v-model:active-preset="activePreset"
      :all-range="allRange"
    />
    <p v-if="loading" role="status" class="message">Loading budget history…</p>
    <p v-else-if="error" role="alert" class="message">
      {{ error }} <BaseButton size="sm" @click="execute">Retry</BaseButton>
    </p>
    <p v-else-if="!data?.started_at" class="message">
      {{ allRange ? 'This period is before budget tracking began.' : 'No budget changes recorded in this period.' }}
    </p>
    <template v-else-if="summary">
      <div class="history-row overview">
        <strong>Total monthly budget</strong>
        <div class="amounts num">
          <span>{{ summary.before }}</span>
          <PhArrowRight :size="16" weight="bold" aria-label="to" />
          <strong>{{ summary.after }}</strong>
        </div>
        <span class="chip num" :class="summary.tone">{{ summary.text }}</span>
      </div>
      <p v-if="summary.missing" class="note">Missing rates for {{ summary.missing }}. Totals are shown in original currencies.</p>
      <p v-if="summary.unassigned" class="note">Some amounts have no currency. A combined change is unavailable.</p>
      <p v-if="data.stale_rates.length" class="note">Older exchange rates used for {{ data.stale_rates.join(', ') }}.</p>
      <div v-if="categories.length" class="tools">
        <div class="segmented" role="group" aria-label="History view">
          <button type="button" :aria-pressed="!timeline" :class="{ on: !timeline }" @click="timeline = false">By category</button>
          <button type="button" :aria-pressed="timeline" :class="{ on: timeline }" @click="timeline = true">Timeline</button>
        </div>
        <select v-model="category" aria-label="Filter budget history by category" class="form-input-sm">
          <option :value="null">All categories</option>
          <option v-for="item in categories" :key="item.id" :value="item.id">{{ item.name }}{{ item.removed ? ' (removed)' : '' }}</option>
        </select>
      </div>
      <p v-if="!rows.length" class="message">
        {{ activePreset === 'All' ? 'No budget changes yet. Your next edit will appear here.' : 'No budget changes recorded in this period.' }}
      </p>
      <ul v-else class="history-rows">
        <li v-for="row in visibleRows" :key="row.key" class="history-row">
          <div class="identity">
            <strong v-if="timeline">{{ row.name }}</strong>
            <button v-else type="button" class="category" :aria-label="`Show changes for ${row.name}`" @click="showCategory(row.categoryId)">
              {{ row.name }} <PhCaretRight :size="13" weight="bold" aria-hidden="true" />
            </button>
            <span class="muted">{{ row.detail }}</span>
          </div>
          <div>
            <div class="amounts num">
              <span>{{ row.before }}</span>
              <PhArrowRight :size="15" weight="bold" aria-label="to" />
              <strong>{{ row.after }}</strong>
            </div>
            <span v-if="row.plan" class="muted plan">Total {{ row.plan }}</span>
          </div>
          <span class="chip num" :class="row.tone">{{ row.text }}</span>
        </li>
      </ul>
      <BaseButton v-if="rows.length > limit" size="sm" @click="limit += pageSize">Show more</BaseButton>
      <p class="note">Changes reflect the monthly plan. Both sides use exchange rates as of {{ fmtDate(data.as_of) }}.</p>
    </template>
  </BaseCard>
</template>

<style scoped>
.history { font-size: 14px; }
.history :deep(.card-header), .tools { flex-wrap: wrap; }
.history .muted, .note { font-size: 12.5px; line-height: 1.5; color: var(--ink-2); }
.message, .tools, .overview { margin: 18px 0 0; }
.note { margin: 10px 0 0; }
.tools, .amounts, .category { display: flex; align-items: center; gap: 10px; }
.tools { justify-content: space-between; }
.tools select { min-width: 0; max-width: 100%; }
.history-rows { list-style: none; margin: 10px 0 0; padding: 0; }
.history-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.5fr) minmax(0, 1fr);
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  overflow-wrap: anywhere;
}
.history-row + .history-row { border-top: 1px solid var(--hairline); }
.overview { border-radius: var(--r-inner); background: var(--glass-accent); font-size: 16px; }
.history-row .chip { justify-self: end; max-width: 100%; font-size: 13px; font-weight: 600; }
.identity { display: grid; gap: 3px; }
.category { color: var(--accent-ink); gap: 4px; font-weight: 600; text-align: left; width: fit-content; }
.category:hover { text-decoration: underline; }
.category svg, .amounts svg { flex: none; }
.amounts { color: var(--ink-2); }
.amounts strong { color: var(--ink); }
.plan { display: block; margin-top: 3px; }
@media (max-width: 900px) {
  .history-row { grid-template-columns: minmax(0, 1fr) auto; gap: 8px; padding: 14px 0; }
  .history-row .chip { grid-column: 2; grid-row: 1; }
  .history-row > :nth-child(2) { grid-column: 1 / -1; }
  .overview { padding: 14px; }
}
@media (max-width: 560px) {
  .history-row { grid-template-columns: minmax(0, 1fr); }
  .history-row .chip { grid-column: 1; grid-row: auto; justify-self: start; }
  .tools select { width: 100%; }
  .amounts { flex-wrap: wrap; gap: 6px; }
}
</style>
