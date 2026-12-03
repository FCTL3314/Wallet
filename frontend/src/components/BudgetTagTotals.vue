<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue'
import { PhCaretRight } from '@phosphor-icons/vue'
import type { ExpenseTemplateItem, TagPlan } from '../api/analytics'
import { getErrorMessage } from '../api/errors'
import { formattedPlan } from '../features/budget/model/plan'
import { fmtMoney } from '../utils/format'
import BaseCard from './BaseCard.vue'
import BaseButton from './BaseButton.vue'

const props = defineProps<{
  groups: TagPlan[]
  currency: string | null
  categories: ExpenseTemplateItem[]
  assignTag: (categoryIds: number[], tag: string) => Promise<void>
}>()
const tagListId = useId()
const selected = ref<number[]>([])
const tag = ref('')
const saving = ref(false)
const saveError = ref('')
const success = ref('')
const overlaps = computed(() => props.groups.reduce((sum, group) => sum + group.count, 0) > props.categories.length)
const tags = computed(() => props.groups.flatMap(group => group.tag ? [group.tag] : []))
const untaggedIds = computed(() => new Set(props.groups.find(group => group.tag === null)?.category_ids))
const rows = computed(() => {
  const membersById = new Map(props.categories.map(category => [category.id, {
    id: category.id,
    name: category.name,
    amount: fmtMoney(category.budgeted_amount, category.currency_code || 'Currency unset'),
  }]))
  return props.groups.map(group => ({
    ...group,
    amount: formattedPlan(group, props.currency),
    members: group.category_ids.flatMap(id => membersById.get(id) ?? []),
  }))
})
const canAssign = computed(() => selected.value.length > 0 && !!tag.value.trim())
const submitLabel = computed(() => selected.value.length ? `Assign tag (${selected.value.length})` : 'Assign tag')

watch(untaggedIds, ids => {
  selected.value = selected.value.filter(id => ids.has(id))
})

async function assign() {
  if (saving.value || !canAssign.value) return
  const entered = tag.value.trim()
  const label = tags.value.find(existing => existing.toLowerCase() === entered.toLowerCase()) ?? entered
  const ids = [...selected.value]
  saving.value = true
  saveError.value = ''
  success.value = ''
  try {
    await props.assignTag(ids, label)
    selected.value = []
    tag.value = ''
    success.value = `Assigned “${label}” to ${ids.length} ${ids.length === 1 ? 'category' : 'categories'}.`
  } catch (error) {
    saveError.value = getErrorMessage(error)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseCard title="Monthly plan by tag">
    <details v-for="group in rows" :key="group.tag ?? ''" class="tag-group">
      <summary>
        <PhCaretRight class="group-caret" :size="14" weight="bold" aria-hidden="true" />
        <span>{{ group.tag ?? 'Untagged' }} <small class="muted">({{ group.count }})</small></span>
        <span class="num">{{ group.amount }}</span>
      </summary>
      <ul class="tag-members">
        <li v-for="member in group.members" :key="member.id">
          <label v-if="group.tag === null">
            <input v-model="selected" type="checkbox" :value="member.id" :disabled="saving" />
            {{ member.name }}
          </label>
          <span v-else>{{ member.name }}</span>
          <span class="num">{{ member.amount }}</span>
        </li>
      </ul>
      <form v-if="group.tag === null" class="assign-tag" @submit.prevent="assign">
        <label>
          Tag selected categories
          <input v-model="tag" type="text" class="form-input-sm" :list="tagListId" :disabled="saving" required />
        </label>
        <datalist :id="tagListId">
          <option v-for="label in tags" :key="label" :value="label" />
        </datalist>
        <BaseButton type="submit" variant="primary" size="sm" :disabled="!canAssign" :loading="saving">{{ submitLabel }}</BaseButton>
      </form>
    </details>
    <p v-if="saveError" role="alert" class="field-error">{{ saveError }}</p>
    <p v-if="success" role="status">{{ success }}</p>
    <p v-if="overlaps" class="muted">A category with several tags counts toward each tag and once in the monthly budget.</p>
  </BaseCard>
</template>

<style scoped>
.tag-group + .tag-group { border-top: 1px solid var(--hairline); }
.tag-group summary { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 8px; min-height: 44px; cursor: pointer; overflow-wrap: anywhere; }
.tag-group summary::-webkit-details-marker { display: none; }
.tag-group[open] .group-caret { transform: rotate(90deg); }
.tag-members { list-style: none; margin: 0 0 10px; padding: 0 0 0 22px; }
.tag-members li { display: flex; align-items: center; justify-content: space-between; gap: 12px; min-height: 32px; overflow-wrap: anywhere; }
.tag-members label { display: inline-flex; gap: 8px; align-items: center; min-height: 40px; cursor: pointer; }
.tag-members input { width: 16px; height: 16px; flex: none; accent-color: var(--accent); }
.num { text-align: right; overflow-wrap: anywhere; }
.assign-tag { display: flex; align-items: flex-end; gap: 8px; flex-wrap: wrap; margin: 0 0 14px 22px; }
.assign-tag label { display: grid; gap: 4px; max-width: 100%; font-size: 13px; }
.assign-tag input { min-width: 0; width: 100%; }
p { margin: 12px 0 0; }
</style>
