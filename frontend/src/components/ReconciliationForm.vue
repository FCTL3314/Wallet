<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef, watch } from 'vue'
import { balanceSnapshotsApi } from '../api/balanceSnapshots'
import { getErrorMessage } from '../api/errors'
import { useAsync } from '../composables/useAsync'
import { eligibleAccounts, reconciliationChanges, type BalanceDraft } from '../features/balances/model/reconciliation'
import type { Reconciliation, ReconciliationAccount } from '../types/reconciliation'
import { fmtDate } from '../utils/format'
import BaseButton from './BaseButton.vue'
import BaseModal from './BaseModal.vue'

const props = defineProps<{ initialDate: string; preferredAccount?: number; completeMissing?: boolean }>()
const emit = defineEmits<{ close: []; saved: [report: Reconciliation] }>()
const selectedDate = ref(props.initialDate)
const pendingDate = ref<string | null>(null)
const drafts = ref<Record<number, BalanceDraft>>({})
const saving = ref(false)
const saveError = ref('')
const {data: report, error, loading, execute} = useAsync(async () => (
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
  <BaseModal :show="true" :title="completeMissing ? 'Complete reconciliation' : 'Reconcile balances'" submit-label="Save balances"
    :cancel-label="completeMissing ? 'Back to summary' : 'Cancel'"
    :dirty="dirty" :submitting="saving" :submit-error="saveError"
    :submit-disabled="loading || pendingDate !== null || !changes.length || report?.date !== selectedDate"
    @close="emit('close')" @submit="save">
    <p v-if="completeMissing"><time :datetime="selectedDate">{{ fmtDate(selectedDate) }}</time></p>
    <div v-else class="form-group">
      <label for="reconciliation-date">Date</label>
      <input id="reconciliation-date" :value="selectedDate" type="date" required :disabled="saving" @change="changeDate" />
      <div v-if="pendingDate !== null" role="alert">
        <p>Changing the date discards the amounts entered for {{ fmtDate(selectedDate) }}.</p>
        <BaseButton size="sm" @click="pendingDate = null">Keep editing</BaseButton>
        <BaseButton size="sm" @click="discardAndChangeDate">Change date</BaseButton>
      </div>
    </div>
    <p v-if="loading" role="status">Loading balances…</p>
    <div v-else-if="error" role="alert">{{ error }} <BaseButton size="sm" @click="execute">Retry</BaseButton></div>
    <template v-else-if="report?.date === selectedDate">
      <p v-if="!accounts.length && completeMissing" class="field-hint">No balances are missing for this selection.</p>
      <p v-else-if="accounts.length && !preferredAccount" class="field-hint">Enter the balances you checked. Leave the other rows as they are.</p>
      <p v-else-if="!accounts.length" class="field-hint">Select a balance-tracked account in Accounts &amp; currencies to start reconciling.</p>
      <div v-for="account in accounts" :key="account.account_id" class="form-group reconciliation-row">
        <label :for="`reconciliation-${account.account_id}`">{{ account.label }}</label>
        <input ref="amountInputs" :id="`reconciliation-${account.account_id}`" type="number" step="0.00000001"
          :value="drafts[account.account_id]?.value ?? account.amount_text ?? ''" :disabled="saving"
          @input="updateAmount(account, ($event.target as HTMLInputElement).value)" />
        <small v-if="account.amount !== null" class="field-hint">Already recorded for this date. Edit the amount to correct it.</small>
        <div v-if="account.previous_amount_text !== null && account.previous_date" class="previous-balance field-hint">
          <span>{{ account.currency }} {{ account.previous_amount_text }} on {{ fmtDate(account.previous_date) }}</span>
          <BaseButton v-if="account.amount === null" size="sm" :disabled="saving" @click="updateAmount(account, account.previous_amount_text)">Same balance</BaseButton>
        </div>
      </div>
    </template>
    <BaseButton v-if="saveError" size="sm" @click="reload">Reload this date</BaseButton>
  </BaseModal>
</template>

<style scoped>
.reconciliation-row { padding-top: 12px; border-top: 1px solid var(--hairline); }
.previous-balance { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 12px; }
</style>
