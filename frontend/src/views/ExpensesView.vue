<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { analyticsApi, type ExpenseTemplateItem } from '../api/analytics'
import { expenseCategoriesApi } from '../api/references'
import { usePreferredCurrency } from '../composables/useConversionTarget'
import { fmtMoney } from '../utils/format'
import { useAsync } from '../composables/useAsync'
import { useTable, createColumnHelper } from '../composables/useTable'
import { useCrudModal } from '../composables/useCrudModal'
import BaseCard from '../components/BaseCard.vue'
import BaseModal from '../components/BaseModal.vue'
import BaseDataTable from '../components/BaseDataTable.vue'
import BaseStatCard from '../components/BaseStatCard.vue'
import BaseButton from '../components/BaseButton.vue'
import EditDeleteActions from '../components/EditDeleteActions.vue'

interface ExpenseCategoryForm {
  name: string
  budgeted_amount: number
  tags: string[]
}

const MONTHS_PER_YEAR = 12

const {data: template, loading, error, execute: load} = useAsync(async () => (await analyticsApi.expenseTemplate()).data)
const tagInput = ref('')

const budgetCurrency = usePreferredCurrency()
const annualTotal = computed(() => (template.value?.total ?? 0) * MONTHS_PER_YEAR)

const amountFieldLabel = computed(() =>
  budgetCurrency.value ? `Monthly budget (${budgetCurrency.value})` : 'Monthly budget',
)

function addTag() {
  const tag = tagInput.value.trim()
  if (tag && !form.value.tags.includes(tag)) {
    form.value.tags.push(tag)
  }
  tagInput.value = ''
}

function removeTag(tag: string) {
  form.value.tags = form.value.tags.filter(t => t !== tag)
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
  defaultForm: () => ({ name: '', budgeted_amount: 0, tags: [] }),
  toForm: (cat) => ({ name: cat.name, budgeted_amount: cat.budgeted_amount, tags: [...cat.tags] }),
  onCreate: async (data) => {
    const { data: result } = await expenseCategoriesApi.create(data)
    return result as ExpenseTemplateItem
  },
  onUpdate: async (id, data) => {
    const { data: result } = await expenseCategoriesApi.update(id, data)
    return result as ExpenseTemplateItem
  },
  onDelete: async (id) => {
    await expenseCategoriesApi.delete(id)
  },
  afterSave: load,
  afterDelete: load,
})

async function save() {
  form.value.name = form.value.name.trim()
  if (!form.value.name) return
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

onMounted(load)
</script>

<template>
  <div class="sections">
  <div v-if="template?.items.length" class="kpis">
    <BaseStatCard label="Monthly budget">
      <div class="stat-value">
        <span v-if="budgetCurrency" class="stat-currency">{{ budgetCurrency }}</span
        >{{ fmtMoney(template.total) }}
      </div>
      <div class="stat-foot"><span class="muted">{{ template.items.length }} {{ template.items.length === 1 ? 'category' : 'categories' }}</span></div>
    </BaseStatCard>
    <BaseStatCard label="Annual budget">
      <div class="stat-value">
        <span v-if="budgetCurrency" class="stat-currency">{{ budgetCurrency }}</span
        >{{ fmtMoney(annualTotal) }}
      </div>
      <div class="stat-foot"><span class="muted">Monthly budget × {{ MONTHS_PER_YEAR }}</span></div>
    </BaseStatCard>
  </div>

  <BaseCard v-if="error" role="alert">
    <div class="row-between"><span>{{ error }}</span><button class="btn btn--sm" @click="load">Retry</button></div>
  </BaseCard>
  <BaseCard v-else-if="template && !template.items.length" title="Plan your monthly expenses">
    <p class="budget-hint">Add a category such as rent or groceries and the amount you expect to spend each month.</p>
    <BaseButton data-onboarding="add-expense-btn" variant="primary" @click="openCreate">Add budget category</BaseButton>
    <RouterLink v-if="!budgetCurrency" class="btn btn--sm budget-currency-link" to="/references?tab=currencies">Set up a currency</RouterLink>
  </BaseCard>
  <BaseDataTable
    v-else
    title="Budget categories"
    :table="expenseTable"
    :loading="loading"
    :empty="!template?.items.length"
    empty-message="No expense categories yet."
    searchable
    mobile-cards
  >
    <template #actions>
      <div data-onboarding="add-expense-btn" class="actions-slot">
        <BaseButton variant="primary" size="sm" @click="openCreate">Add category</BaseButton>
      </div>
    </template>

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
              {{ fmtMoney(row.original.budgeted_amount, budgetCurrency) }}
            </span>
          </div>
          <span v-if="row.original.tags.length" class="tag-chips">
            <span v-for="tag in row.original.tags" :key="tag" class="tag-chip">{{ tag }}</span>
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
        <td class="col-num">{{ fmtMoney(row.original.budgeted_amount, budgetCurrency) }}</td>
        <td class="col-tags">
          <span class="tag-chips">
            <span v-for="tag in row.original.tags" :key="tag" class="tag-chip">{{ tag }}</span>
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
    :submit-disabled="!form.name.trim()"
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
      <label for="expense-amount">{{ amountFieldLabel }}</label>
      <input id="expense-amount" v-model.number="form.budgeted_amount" type="number" step="0.01" min="0" required />
      <p v-if="!budgetCurrency" class="budget-field-hint">Add a currency in Accounts &amp; currencies to label your budget amounts.</p>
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
          @keydown.enter.prevent="addTag"
          @keydown="onTagKeydown"
          placeholder="Type a tag and press Enter"
        />
      </div>
    </div>
  </BaseModal>
</template>

<style scoped>
.budget-hint, .budget-field-hint {
  line-height: 1.5;
  font-size: 13px;
  color: var(--ink-2);
}
.budget-hint { margin-bottom: 16px; }
.budget-field-hint { margin-top: 6px; }
.budget-currency-link { margin: 4px; }
.actions-slot {
  display: inline-flex;
}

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
