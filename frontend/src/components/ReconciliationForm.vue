<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { PhCheck, PhCopySimple } from '@phosphor-icons/vue'
import { balanceSnapshotsApi } from '../api/balanceSnapshots'
import { getErrorMessage } from '../api/errors'
import { useAsync } from '../composables/useAsync'
import { eligibleAccounts, reconciliationChanges, type BalanceDraft } from '../features/balances/model/reconciliation'
import type { Reconciliation, ReconciliationAccount } from '../types/reconciliation'
import { fmtDate, fmtSignedMoney } from '../utils/format'
import BaseButton from './BaseButton.vue'
import BaseModal from './BaseModal.vue'

const props = defineProps<{ initialDate: string; preferredAccount?: number; completeMissing?: boolean }>()
const emit = defineEmits<{ close: []; saved: [report: Reconciliation] }>()
const selectedDate = ref(props.initialDate)
const pendingDate = ref<string | null>(null)
const drafts = ref<Record<number, BalanceDraft>>({})
const saving = ref(false)
const saveError = ref('')
const { data: report, error, loading, execute } = useAsync(async () => (
  await balanceSnapshotsApi.reconciliation(selectedDate.value)
).data)

const amountInputs = useTemplateRef<HTMLInputElement[]>('amountInputs')
const accounts = computed(() => {
  const eligible = eligibleAccounts(report.value?.accounts ?? [], props.preferredAccount)
  if (!props.completeMissing) return eligible
  return eligible.filter(account => account.track_balance && account.amount === null &&
    (props.preferredAccount === undefined || props.preferredAccount === account.account_id))
})
const changes = computed(() => reconciliationChanges(accounts.value, drafts.value))
const dirty = computed(() => changes.value.length > 0)

const filledCount = computed(() =>
  accounts.value.filter(account => {
    const draft = drafts.value[account.account_id]
    if (draft) return draft.value.trim() !== ''
    return account.amount_text !== null
  }).length,
)

const progressPct = computed(() =>
  accounts.value.length ? Math.round((filledCount.value / accounts.value.length) * 100) : 0,
)

const fillableUnchanged = computed(() =>
  accounts.value.filter(account => {
    if (account.amount !== null || account.previous_amount_text === null) return false
    const draft = drafts.value[account.account_id]
    return !draft || draft.value.trim() === ''
  }),
)

function fillAllUnchanged() {
  for (const account of fillableUnchanged.value) {
    if (account.previous_amount_text !== null) {
      updateAmount(account, account.previous_amount_text)
    }
  }
}

function liveDelta(account: ReconciliationAccount): { value: number; text: string } | null {
  if (account.previous_amount_text === null) return null
  const raw = drafts.value[account.account_id]?.value ?? account.amount_text
  if (raw === null || raw === undefined || !raw.trim()) return null
  if (raw.trim() === account.previous_amount_text) return { value: 0, text: 'Unchanged' }
  const current = Number(raw)
  const previous = Number(account.previous_amount_text)
  if (!Number.isFinite(current) || !Number.isFinite(previous)) return null
  if (Math.abs(current) > Number.MAX_SAFE_INTEGER || Math.abs(previous) > Number.MAX_SAFE_INTEGER) return null
  const delta = current - previous
  return { value: delta, text: fmtSignedMoney(delta, account.currency) }
}

watch(report, async () => {
  if (!props.completeMissing || !accounts.value.length) return
  await nextTick()
  amountInputs.value?.find(input => input.id === `reconciliation-${accounts.value[0]?.account_id}`)?.focus()
})

function updateAmount(account: ReconciliationAccount, value: string) {
  drafts.value[account.account_id] = { value, expected: account.amount_text }
  saveError.value = ''
}

function changeDate(event: Event) {
  const input = event.target as HTMLInputElement
  if (dirty.value) {
    pendingDate.value = input.value
    input.value = selectedDate.value
  } else {
    selectedDate.value = input.value
  }
}

function discardAndChangeDate() {
  if (pendingDate.value !== null) selectedDate.value = pendingDate.value
  pendingDate.value = null
}

function reload() {
  drafts.value = {}
  saveError.value = ''
  execute()
}

watch(selectedDate, value => {
  drafts.value = {}
  saveError.value = ''
  if (value) execute()
}, { immediate: true })

async function save() {
  if (!changes.value.length || saving.value || loading.value || report.value?.date !== selectedDate.value) return
  saving.value = true
  saveError.value = ''
  try {
    const { data } = await balanceSnapshotsApi.reconcile(selectedDate.value, changes.value)
    emit('saved', data)
  } catch (reason) {
    saveError.value = getErrorMessage(reason)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BaseModal
    :show="true"
    :title="completeMissing ? 'Complete balance check' : 'Update balances'"
    submit-label="Save balances"
    :cancel-label="completeMissing ? 'Back to summary' : 'Cancel'"
    :dirty="dirty"
    :submitting="saving"
    :submit-error="saveError"
    :submit-disabled="loading || pendingDate !== null || !changes.length || report?.date !== selectedDate"
    @close="emit('close')"
    @submit="save"
  >
    <p v-if="completeMissing" class="rec-date-pill">
      <time :datetime="selectedDate">{{ fmtDate(selectedDate) }}</time>
    </p>
    <div v-else class="form-group">
      <label for="reconciliation-date">Check date</label>
      <input id="reconciliation-date" :value="selectedDate" type="date" required :disabled="saving" @change="changeDate" />
      <div v-if="pendingDate !== null" class="callout callout--warn rec-date-warn" role="alert">
        <p>Changing the date discards the amounts entered for {{ fmtDate(selectedDate) }}.</p>
        <div class="row">
          <BaseButton size="sm" @click="pendingDate = null">Keep editing</BaseButton>
          <BaseButton size="sm" @click="discardAndChangeDate">Change date</BaseButton>
        </div>
      </div>
    </div>

    <p v-if="loading" role="status" class="muted">Loading balances…</p>
    <div v-else-if="error" class="callout callout--warn" role="alert">
      <span>{{ error }}</span>
      <BaseButton size="sm" @click="execute">Retry</BaseButton>
    </div>
    <template v-else-if="report?.date === selectedDate">
      <p v-if="!accounts.length && completeMissing" class="field-hint">No balances are missing for this selection.</p>
      <p v-else-if="!accounts.length" class="field-hint">Select a balance-tracked account in Accounts &amp; currencies to start tracking.</p>
      <template v-else>
        <div class="rec-toolbar">
          <div class="rec-progress-info">
            <span class="label">{{ filledCount }} of {{ accounts.length }} filled</span>
            <div class="bar bar--good rec-bar" aria-hidden="true">
              <span :style="{ width: `${progressPct}%` }" />
            </div>
          </div>
          <button
            v-if="fillableUnchanged.length > 1"
            type="button"
            class="btn btn--sm"
            :disabled="saving"
            @click="fillAllUnchanged"
          >
            <PhCopySimple :size="14" weight="bold" aria-hidden="true" />
            Copy all unchanged ({{ fillableUnchanged.length }})
          </button>
        </div>

        <p v-if="!preferredAccount" class="rec-lead muted">
          Enter balances you checked. Leave untouched accounts empty to save only the rows you confirm.
        </p>

        <div class="rec-list">
          <div
            v-for="account in accounts"
            :key="account.account_id"
            class="form-group reconciliation-row"
            :class="{ 'reconciliation-row--filled': (drafts[account.account_id]?.value ?? account.amount_text ?? '').trim() !== '' }"
          >
            <div class="rec-row-head">
              <label :for="`reconciliation-${account.account_id}`">{{ account.label }}</label>
              <span
                v-if="liveDelta(account)"
                class="chip rec-delta"
                :class="liveDelta(account)!.value > 0 ? 'chip--income' : liveDelta(account)!.value < 0 ? 'chip--expense' : ''"
              >
                <PhCheck v-if="liveDelta(account)!.value === 0" :size="11" weight="bold" aria-hidden="true" />
                {{ liveDelta(account)!.text }}
              </span>
            </div>

            <input
              ref="amountInputs"
              :id="`reconciliation-${account.account_id}`"
              type="number"
              step="0.00000001"
              :placeholder="account.previous_amount_text ?? '0.00'"
              :value="drafts[account.account_id]?.value ?? account.amount_text ?? ''"
              :disabled="saving"
              @input="updateAmount(account, ($event.target as HTMLInputElement).value)"
            />
            <small v-if="account.amount !== null" class="field-hint">Already recorded for this date. Edit to correct.</small>
            <div v-if="account.previous_amount_text !== null && account.previous_date" class="previous-balance field-hint">
              <span class="num">Last: {{ account.currency }} {{ account.previous_amount_text }} · {{ fmtDate(account.previous_date) }}</span>
              <BaseButton v-if="account.amount === null" size="sm" :disabled="saving" @click="updateAmount(account, account.previous_amount_text)">Same balance</BaseButton>
            </div>
          </div>
        </div>
      </template>
    </template>
    <BaseButton v-if="saveError" size="sm" class="rec-reload" @click="reload">Reload this date</BaseButton>
  </BaseModal>
</template>

<style scoped>
.rec-date-pill {
  display: inline-flex;
  padding: 5px 12px;
  border-radius: var(--r-pill);
  background: var(--glass-accent);
  color: var(--accent-ink);
  font-size: 13px;
  font-weight: 600;
  margin: -6px 0 14px;
}

.rec-date-warn {
  margin-top: 10px;
}

.rec-date-warn p {
  margin: 0;
}

.rec-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}

.rec-progress-info {
  display: grid;
  gap: 5px;
  min-width: 140px;
  flex: 1;
}

.rec-bar {
  height: 6px;
}

.rec-lead {
  font-size: 12.5px;
  line-height: 1.45;
  margin: 0 0 12px;
}

.rec-list {
  display: grid;
  gap: 10px;
}

.reconciliation-row {
  margin: 0;
  padding: 12px 14px;
  border-radius: var(--r-inner);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
  transition: border-color var(--t-fast) var(--ease);
}

.reconciliation-row--filled {
  border-color: color-mix(in srgb, var(--accent) 45%, var(--hairline));
}

.rec-row-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
  flex-wrap: wrap;
}

.rec-row-head label {
  margin: 0;
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
  text-transform: none;
  color: var(--ink);
}

.rec-delta {
  font-size: 11px;
  padding: 2px 8px;
  font-variant-numeric: tabular-nums;
}

.field-hint {
  display: block;
  margin-top: 6px;
  font-size: 12px;
  color: var(--ink-3);
}

.previous-balance {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
}

.rec-reload {
  margin-top: 10px;
}
</style>
