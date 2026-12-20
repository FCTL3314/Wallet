<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { PhClockCounterClockwise } from '@phosphor-icons/vue'
import { analyticsApi, type ExpenseTemplateItem } from '../api/analytics'
import { expenseCategoriesApi } from '../api/references'
import { useConversionTarget, usePreferredCurrency } from '../composables/useConversionTarget'
import { useReferencesStore } from '../stores/references'
import { categoryChanges, formattedPlan, nativePlanAmounts } from '../features/budget/model/plan'
import { fmtMoney } from '../utils/format'
import { useAsync } from '../composables/useAsync'
import { useTable, createColumnHelper } from '../composables/useTable'
import { useCrudModal } from '../composables/useCrudModal'
import BaseCard from '../components/BaseCard.vue'
import BaseModal from '../components/BaseModal.vue'
import BaseDataTable from '../components/BaseDataTable.vue'
import BaseButton from '../components/BaseButton.vue'
import EditDeleteActions from '../components/EditDeleteActions.vue'
import BudgetTagTotals from '../components/BudgetTagTotals.vue'
import BudgetComparison from '../components/BudgetComparison.vue'
import BudgetHistory from '../components/BudgetHistory.vue'

interface ExpenseCategoryForm {
  name: string
  budgeted_amount: number | ''
  currency_code: string | null
  tags: string[]
}

const refs = useReferencesStore()
const {currencies, loaded: refsLoaded, error: refsError} = storeToRefs(refs)
const preferredCurrency = usePreferredCurrency()
const {convertTo: reportCurrency} = useConversionTarget()
const {data: template, loading, error, execute: load} = useAsync(async () =>
  (await analyticsApi.expenseTemplate({convert_to: reportCurrency.value || undefined})).data,
  { keepPreviousData: true },
)
const tagInput = ref('')
const showHistory = ref(false)
const monthlyPlan = computed(() => template.value && formattedPlan(template.value, template.value.currency))
const annualPlan = computed(() => template.value && formattedPlan(template.value, template.value.currency, 12))
const nativeChips = computed(() => {
  const plan = template.value
  if (!plan) return []
  return nativePlanAmounts(plan)
})
const showNativeChips = computed(() => {
  const plan = template.value
  return !!plan && plan.total !== null && Object.keys(plan.totals).some(code => code !== plan.currency)
})
const existingTags = computed(() => template.value?.by_tag.flatMap(group => group.tag ? [group.tag] : []) ?? [])
const selectedTagFilter = ref<string | null>(null)

function filterByTag(tag: string) {
  selectedTagFilter.value = selectedTagFilter.value === tag ? null : tag
  expenseTable.setGlobalFilter(selectedTagFilter.value ?? '')
}

function addTag(suggestion = tagInput.value) {
  const tag = suggestion.trim()
  const key = tag.toLowerCase()
  if (tag && !form.value.tags.some(item => item.toLowerCase() === key)) {
    form.value.tags.push(existingTags.value.find(item => item.toLowerCase() === key) ?? tag)
  }
  tagInput.value = ''
}

function removeTag(tag: string) {
  form.value.tags = form.value.tags.filter(t => t !== tag)
}

async function assignTag(categoryIds: number[], tag: string) {
  try {
    await expenseCategoriesApi.assignTag(categoryIds, tag)
  } finally {
    await load()
  }
}

function onTagKeydown(e: KeyboardEvent) {
  if (e.key === ',') {
    e.preventDefault()
    addTag()
  }
}

const expColHelper = createColumnHelper<ExpenseTemplateItem>()

const expenseItems = computed<ExpenseTemplateItem[]>(() => template.value?.items ?? [])

const expenseColumns = [
  expColHelper.accessor('name', {
    id: 'name',
    header: 'Category',
    enableSorting: true,
  }),
  expColHelper.accessor('budgeted_amount', {
    id: 'budgeted_amount',
    header: 'Monthly budget',
    enableSorting: true,
    meta: { class: 'col-num' },
  }),
  expColHelper.accessor(item => item.tags.join(' '), {
    id: 'tags',
    header: 'Tags',
    enableSorting: false,
  }),
  expColHelper.display({
    id: 'actions',
    header: '',
    enableSorting: false,
  }),
]

const { table: expenseTable } = useTable(
  expenseColumns as import('../composables/useTable').ColumnDef<ExpenseTemplateItem>[],
  expenseItems,
  { globalFilter: true },
)

const {
  showModal,
  editing,
  removingId,
  saving,
  dirty,
  saveError,
  newId,
  form,
  openCreate: crudOpenCreate,
  openEdit: crudOpenEdit,
  save: saveCategory,
  remove,
} = useCrudModal<ExpenseTemplateItem, ExpenseCategoryForm>({
  defaultForm: () => ({ name: '', budgeted_amount: '', currency_code: preferredCurrency.value || null, tags: [] }),
  toForm: (cat) => ({ name: cat.name, budgeted_amount: cat.budgeted_amount, currency_code: cat.currency_code, tags: [...cat.tags] }),
  onCreate: async (data) => {
    const payload = { ...data, budgeted_amount: Number(data.budgeted_amount) || 0 }
    const { data: result } = await expenseCategoriesApi.create(payload)
    return result
  },
  onUpdate: async (id, data) => {
    const normalized = { ...data, budgeted_amount: Number(data.budgeted_amount) || 0 }
    const changes = editing.value ? categoryChanges(editing.value, normalized) : normalized
    const { data: result } = await expenseCategoriesApi.update(id, changes)
    return result
  },
  onDelete: async (id) => {
    await expenseCategoriesApi.delete(id)
  },
  afterSave: load,
  afterDelete: load,
})

const suggestedTags = computed(() => {
  const selected = new Set(form.value.tags.map(tag => tag.toLowerCase()))
  const search = tagInput.value.trim().toLowerCase()
  return existingTags.value.filter(tag => !selected.has(tag.toLowerCase()) && tag.toLowerCase().includes(search)).slice(0, 6)
})

async function save() {
  form.value.name = form.value.name.trim()
  if (!form.value.name || !form.value.currency_code) return
  addTag()
  await saveCategory()
}

function openCreate() {
  tagInput.value = ''
  crudOpenCreate()
}

function openEdit(cat: ExpenseTemplateItem) {
  tagInput.value = ''
  crudOpenEdit(cat)
}

watch([reportCurrency, refsLoaded], () => {
  if (refsLoaded.value) load()
}, { immediate: true })
</script>

<template>
  <div class="sections">
  <BaseCard v-if="refsError" role="alert">
    <div class="row-between"><span>{{ refsError }}</span><button class="btn btn--sm" @click="refs.fetchAll">Retry</button></div>
  </BaseCard>
  <BaseCard v-if="template" :title="template.items.length ? 'Baseline monthly plan' : 'Plan your monthly expenses'" class="budget-overview">
    <template #actions>
      <div class="row budget-actions">
        <BaseButton size="sm" :aria-expanded="showHistory" @click="showHistory = !showHistory">
          <PhClockCounterClockwise :size="16" weight="bold" aria-hidden="true" />
          {{ showHistory ? 'Hide history' : 'History' }}
        </BaseButton>
        <div data-onboarding="add-expense-btn">
          <BaseButton v-if="currencies.length" variant="primary" size="sm" @click="openCreate">+ Add category</BaseButton>
          <RouterLink v-else class="btn btn--sm" to="/references?tab=currencies">Set up a currency</RouterLink>
        </div>
      </div>
    </template>
    <p v-if="!template.items.length" class="budget-hint">Add a category such as rent or groceries and the amount you expect to spend each month.</p>
    <div class="budget-figures">
      <div v-if="template.items.length" class="budget-hero">
        <div class="stat-value plan-amount">{{ monthlyPlan }}</div>
        <div class="stat-foot muted">{{ annualPlan }} per year · {{ template.items.length }} {{ template.items.length === 1 ? 'category' : 'categories' }}</div>
        <div v-if="showNativeChips" class="budget-native-chips">
          <span v-for="chip in nativeChips" :key="chip" class="chip num">{{ chip }}</span>
        </div>
      </div>
      <label v-if="currencies.length > 1" class="report-currency">
        <span class="label">Show totals in</span>
        <select v-model="reportCurrency" class="form-input-sm">
          <option v-for="currency in currencies" :key="currency.id" :value="currency.code">{{ currency.code }}</option>
        </select>
      </label>
    </div>
    <p v-if="template.missing_rates.length" class="budget-hint">Missing rates for {{ template.missing_rates.join(', ') }}. Amounts are shown in their original currencies.</p>
    <p v-if="template.unassigned_amount" class="budget-hint">Assign a currency to the unlabelled categories to include them in converted totals.</p>
    <p v-if="template.stale_rates.length" class="budget-hint">Totals use an older exchange rate for {{ template.stale_rates.join(', ') }}.</p>
  </BaseCard>
  <BudgetHistory v-if="showHistory && template" :currency="template.currency" :items="expenseItems" />
  <BudgetComparison v-if="template?.items.length && template.currency" :currency="template.currency" :plan-version="expenseItems" />
  <BudgetTagTotals
    v-if="template?.items.length"
    :groups="template.by_tag"
    :currency="template.currency"
    :categories="template.items"
    :plan-total="template.total"
    :assign-tag="assignTag"
    @filter-tag="filterByTag"
  />

  <BaseCard v-if="error" role="alert">
    <div class="row-between"><span>{{ error }}</span><button class="btn btn--sm" @click="load">Retry</button></div>
  </BaseCard>
  <BaseDataTable
    v-else-if="!template || template.items.length"
    title="Budget categories"
    :table="expenseTable"
    :loading="loading"
    :empty="!template?.items.length"
    empty-message="No expense categories yet."
    searchable
    mobile-cards
  >
    <template #card="{ rows }">
      <li
        v-for="(row, index) in rows"
        :key="row.original.id"
        class="row-card table-row"
        :style="{ '--i': String(Math.min(index, 15)) }"
        :class="{ removing: row.original.id === removingId, 'row-new': row.original.id === newId }"
      >
        <div class="row-card-body">
          <div class="row-card-top">
            <span class="row-card-title">{{ row.original.name }}</span>
            <span class="row-card-amount row-card-amount--expense num">
              {{ fmtMoney(row.original.budgeted_amount, row.original.currency_code || 'Currency unset') }}
            </span>
          </div>
          <span v-if="row.original.tags.length" class="tag-chips">
            <button v-for="tag in row.original.tags" :key="tag" type="button" class="tag-chip tag-chip--btn" @click="filterByTag(tag)">{{ tag }}</button>
          </span>
        </div>
        <div class="row-card-actions">
          <EditDeleteActions :item-name="row.original.name" @edit="openEdit(row.original)" @confirm="remove(row.original.id)" />
        </div>
      </li>
    </template>

    <template #body="{ rows }">
      <tr
        v-for="(row, index) in rows"
        :key="row.original.id"
        class="table-row"
        :style="{ '--i': String(Math.min(index, 15)) }"
        :class="{ removing: row.original.id === removingId, 'row-new': row.original.id === newId }"
      >
        <td class="col-name">{{ row.original.name }}</td>
        <td class="col-num">{{ fmtMoney(row.original.budgeted_amount, row.original.currency_code || 'Currency unset') }}</td>
        <td class="col-tags">
          <span class="tag-chips">
            <button v-for="tag in row.original.tags" :key="tag" type="button" class="tag-chip tag-chip--btn" @click="filterByTag(tag)">{{ tag }}</button>
          </span>
        </td>
        <td class="col-actions">
          <EditDeleteActions :item-name="row.original.name" @edit="openEdit(row.original)" @confirm="remove(row.original.id)" />
        </td>
      </tr>
    </template>
  </BaseDataTable>
  </div>

  <BaseModal
    :show="showModal"
    :submitting="saving"
    :submit-error="saveError"
    :dirty="dirty || !!tagInput.trim()"
    :submit-disabled="!form.name.trim() || !form.currency_code"
    :title="editing ? 'Edit budget category' : 'New budget category'"
    :submit-label="editing ? 'Save changes' : 'Add category'"
    @close="showModal = false"
    @submit="save"
  >
    <div class="form-group">
      <label for="expense-name">Name</label>
      <input id="expense-name" v-model="form.name" placeholder="e.g. Groceries" required />
    </div>
    <div class="form-group">
      <label for="expense-amount">Monthly budget</label>
      <input id="expense-amount" v-model.number="form.budgeted_amount" type="number" step="0.00000001" min="0" placeholder="0.00" required />
    </div>
    <div class="form-group">
      <label for="expense-currency">Currency</label>
      <select id="expense-currency" v-model="form.currency_code" required>
        <option :value="null" disabled>Choose a currency</option>
        <option v-for="currency in currencies" :key="currency.id" :value="currency.code">{{ currency.code }}</option>
      </select>
      <RouterLink v-if="!currencies.length" class="budget-currency-link" to="/references?tab=currencies">Set up a currency</RouterLink>
    </div>
    <div class="form-group">
      <label for="expense-tags">Tags (optional)</label>
      <div class="tag-input-wrap">
        <span v-for="tag in form.tags" :key="tag" class="tag-chip">
          {{ tag }}<button type="button" class="tag-remove" :aria-label="`Remove tag ${tag}`" @click="removeTag(tag)">×</button>
        </span>
        <input
          id="expense-tags"
          v-model="tagInput"
          class="tag-text-input"
          @keydown.enter.prevent="addTag()"
          @keydown="onTagKeydown"
          placeholder="Type a tag and press Enter"
        />
      </div>
      <div v-if="suggestedTags.length" class="tag-suggestions" role="group" aria-label="Existing tags">
        <button v-for="tag in suggestedTags" :key="tag" type="button" class="btn btn--sm" @click="addTag(tag)">{{ tag }}</button>
      </div>
    </div>
  </BaseModal>
</template>

<style scoped>
.budget-overview {
  background-image: var(--glass-hero-art), radial-gradient(ellipse at top right, var(--glass-accent), transparent 74%);
}
.budget-overview :deep(.card-header), .budget-actions { flex-wrap: wrap; }
.budget-figures { display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 16px; }
.budget-hero { display: grid; gap: 8px; min-width: 0; }
.budget-native-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
.budget-overview .budget-hint { margin: 12px 0 0; }
.report-currency { display: flex; align-items: center; gap: 8px; color: var(--ink-2); font-size: 13px; }
.report-currency select { width: auto; }
.plan-amount { overflow-wrap: anywhere; font-size: clamp(32px, 4vw, 44px); }
.tag-chip--btn { cursor: pointer; transition: border-color var(--t-fast) var(--ease), color var(--t-fast) var(--ease); }
@media (hover: hover) {
  .tag-chip--btn:hover { border-color: var(--accent); color: var(--accent-ink); }
}
.tag-suggestions { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.budget-hint, .budget-field-hint {
  line-height: 1.5;
  font-size: 13px;
  color: var(--ink-2);
}
.budget-hint { margin-bottom: 16px; }
.budget-field-hint { margin-top: 6px; }
.budget-currency-link { margin: 4px; }
.col-actions {
  white-space: nowrap;
  text-align: right;
}

.col-name {
  overflow-wrap: anywhere;
}

.col-tags {
  max-width: 260px;
}

.tag-remove {
  background: none;
  border: none;
  color: var(--ink-4);
  cursor: pointer;
  font-size: 13px;
  line-height: 1;
  padding: 0;
  margin-left: 2px;
}

@media (hover: hover) {
  .tag-remove:hover { color: var(--ink-2); }
}

.tag-input-wrap {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  border: 1px solid var(--hairline-strong);
  border-radius: var(--r-inner);
  background: var(--glass-control);
  min-height: 40px;
  transition: border-color var(--t-fast) var(--ease), box-shadow var(--t-fast) var(--ease);
}

.tag-input-wrap:focus-within {
  border-color: var(--accent);
  box-shadow: var(--focus-ring);
}

.tag-text-input {
  border: none;
  background: transparent;
  outline: none;
  color: inherit;
  font-size: 14px;
  min-width: 80px;
  flex: 1;
  padding: 0;
}
</style>
