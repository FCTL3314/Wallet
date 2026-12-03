<script setup lang="ts">
import { computed } from 'vue'
import { missingMeasurementDates } from '../features/balances/model/reconciliation'
import type { Reconciliation } from '../types/reconciliation'
import { fmtDate, fmtMoney, fmtSignedMoney } from '../utils/format'
import BaseButton from './BaseButton.vue'

const props = defineProps<{ report: Reconciliation }>()
const emit = defineEmits<{ complete: [date: string, accountId: number] }>()
const income = computed(() => Object.entries(props.report.income_by_currency))
const rows = computed(() => props.report.accounts.map(account => ({
  account,
  missingDates: missingMeasurementDates(props.report, account),
})))
</script>

<template>
  <div class="reconciliation-report">
    <strong v-if="report.previous_date">{{ fmtDate(report.previous_date) }} → {{ fmtDate(report.date) }}</strong>
    <strong v-else>{{ fmtDate(report.date) }} · First reconciliation</strong>
    <p v-if="report.previous_date" class="muted">
      Income includes entries after {{ fmtDate(report.previous_date) }} through the end of {{ fmtDate(report.date) }}.
    </p>
    <p v-else class="muted">These balances establish the starting point for the next reconciliation.</p>
    <div v-if="report.previous_date">
      <div class="label">Income received</div>
      <span v-if="!income.length">No income recorded in this interval.</span>
      <div v-for="[code, amount] in income" :key="code" class="num">{{ fmtMoney(amount, code) }}</div>
    </div>
    <div>
      <div class="label">Balance coverage</div>
      <span>{{ report.recorded_count }} of {{ report.tracked_count }} currently tracked accounts recorded on {{ fmtDate(report.date) }}.</span>
    </div>
    <ul class="reconciliation-accounts">
      <li v-for="{ account, missingDates } in rows" :key="account.account_id">
        <div>
          <strong>{{ account.label }}</strong> <small v-if="!account.track_balance" class="muted">Income only</small>
          <div v-if="account.previous_date && account.previous_amount !== null && (account.amount !== null || account.last_recorded_date !== account.previous_date)" class="muted">
            {{ fmtMoney(account.previous_amount, account.currency) }} on {{ fmtDate(account.previous_date) }}
          </div>
        </div>
        <div>
          <span v-if="account.amount !== null" class="num">{{ fmtMoney(account.amount, account.currency) }}</span>
          <span v-else class="muted">No measurement on this date</span>
          <div v-if="account.amount === null && account.last_recorded_date && account.last_recorded_amount !== null" class="muted">
            Last recorded {{ fmtMoney(account.last_recorded_amount, account.currency) }} on {{ fmtDate(account.last_recorded_date) }}
          </div>
          <div v-if="account.delta !== null" class="num">{{ fmtSignedMoney(account.delta, account.currency) }} change</div>
          <div v-else-if="account.amount !== null" class="muted">
            {{ account.previous_date ? 'No measurement on the opening date' : 'First measurement' }}
          </div>
          <div v-if="missingDates.length" class="missing-measurements">
            <BaseButton v-for="date in missingDates" :key="date" size="sm"
              :aria-label="`Record balance for ${account.label} on ${fmtDate(date)}`"
              @click="emit('complete', date, account.account_id)">
              Record for {{ fmtDate(date) }}
            </BaseButton>
          </div>
        </div>
      </li>
    </ul>
    <div v-if="report.previous_date">
      <div class="label">Estimated spending</div>
      <strong v-if="report.estimated_spending !== null">{{ fmtMoney(report.estimated_spending, report.reporting_currency) }}</strong>
      <span v-else-if="report.comparable_count < report.tracked_count || !report.tracked_count" class="muted">Requires a measurement on both dates for every tracked account.</span>
      <span v-else class="muted">Choose a reporting currency and supply its exchange rates to see the estimate.</span>
      <p v-if="report.estimated_spending !== null" class="muted">Recorded income minus the change in the accounts currently selected for reconciliation, valued at closing rates. Transfers outside these accounts also affect the estimate.</p>
    </div>
  </div>
</template>

<style scoped>
.reconciliation-report { display: grid; gap: 14px; }
.reconciliation-report p { margin: 0; }
.reconciliation-accounts { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
.reconciliation-accounts li { display: flex; justify-content: space-between; gap: 4px 12px; flex-wrap: wrap; }
.missing-measurements { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
</style>
