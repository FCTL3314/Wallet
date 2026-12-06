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
const fullyRecorded = computed(
  () => props.report.tracked_count > 0 && props.report.recorded_count >= props.report.tracked_count,
)
</script>

<template>
  <div class="reconciliation-report">
    <div class="rr-head">
      <strong class="rr-period" v-if="report.previous_date">
        {{ fmtDate(report.previous_date) }} → {{ fmtDate(report.date) }}
      </strong>
      <strong class="rr-period" v-else>{{ fmtDate(report.date) }} · First check</strong>
      <span class="chip" :class="fullyRecorded ? 'chip--income' : 'chip--warn'">
        {{ report.recorded_count }} / {{ report.tracked_count }} tracked recorded
      </span>
    </div>

    <p v-if="report.previous_date" class="muted rr-sub">
      Income covers entries after {{ fmtDate(report.previous_date) }} through {{ fmtDate(report.date) }}.
    </p>
    <p v-else class="muted rr-sub">
      These opening balances establish the starting point for your next balance check.
    </p>

    <div v-if="report.previous_date" class="rr-summary-grid">
      <div class="rr-tile">
        <span class="label">Income received</span>
        <div v-if="income.length" class="rr-tile-list">
          <strong v-for="[code, amount] in income" :key="code" class="num up">{{ fmtMoney(amount, code) }}</strong>
        </div>
        <span v-else class="muted rr-tile-empty">None in this interval</span>
      </div>

      <div class="rr-tile" :class="{ 'rr-tile--spending': report.estimated_spending !== null }">
        <span class="label">Estimated spending</span>
        <strong v-if="report.estimated_spending !== null" class="num down rr-spending-num">
          {{ fmtMoney(report.estimated_spending, report.reporting_currency) }}
        </strong>
        <span v-else-if="report.comparable_count < report.tracked_count || !report.tracked_count" class="muted rr-tile-empty">
          Needs both dates on every tracked account ({{ report.comparable_count }}/{{ report.tracked_count }})
        </span>
        <span v-else class="muted rr-tile-empty">
          Set a base currency &amp; exchange rates to calculate
        </span>
      </div>
    </div>

    <div class="rr-section">
      <div class="label">Accounts</div>
      <ul class="reconciliation-accounts">
        <li v-for="{ account, missingDates } in rows" :key="account.account_id" class="rr-acc-card">
          <div class="rr-acc-left">
            <div class="rr-acc-name-row">
              <strong>{{ account.label }}</strong>
              <span v-if="!account.track_balance" class="chip rr-chip-sm">Income only</span>
            </div>
            <div
              v-if="account.previous_date && account.previous_amount !== null && (account.amount !== null || account.last_recorded_date !== account.previous_date)"
              class="muted rr-acc-prev num"
            >
              Prev: {{ fmtMoney(account.previous_amount, account.currency) }} · {{ fmtDate(account.previous_date) }}
            </div>
          </div>

          <div class="rr-acc-right">
            <span v-if="account.amount !== null" class="num rr-acc-val">{{ fmtMoney(account.amount, account.currency) }}</span>
            <span v-else class="muted rr-acc-missing">Not recorded</span>
            <div v-if="account.amount === null && account.last_recorded_date && account.last_recorded_amount !== null" class="muted rr-acc-prev num">
              Last: {{ fmtMoney(account.last_recorded_amount, account.currency) }} · {{ fmtDate(account.last_recorded_date) }}
            </div>
            <span
              v-if="account.delta !== null"
              class="chip rr-chip-sm num"
              :class="account.delta > 0 ? 'chip--income' : account.delta < 0 ? 'chip--expense' : ''"
            >
              {{ fmtSignedMoney(account.delta, account.currency) }}
            </span>
            <div v-else-if="account.amount !== null" class="muted rr-acc-prev">
              {{ account.previous_date ? 'No opening snapshot' : 'First measurement' }}
            </div>
            <div v-if="missingDates.length" class="missing-measurements">
              <BaseButton
                v-for="date in missingDates"
                :key="date"
                size="sm"
                :aria-label="`Record balance for ${account.label} on ${fmtDate(date)}`"
                @click="emit('complete', date, account.account_id)"
              >
                Record for {{ fmtDate(date) }}
              </BaseButton>
            </div>
          </div>
        </li>
      </ul>
    </div>

    <p v-if="report.previous_date && report.estimated_spending !== null" class="muted rr-footnote">
      Calculated as income minus the change in balance-tracked accounts at closing rates. Unconverted salary arriving right before the check date or external transfers also affect this estimate.
    </p>
  </div>
</template>

<style scoped>
.reconciliation-report {
  display: grid;
  gap: 14px;
}

.rr-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.rr-period {
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 600;
  color: var(--ink);
}

.rr-sub,
.rr-footnote {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.5;
}

.rr-summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(180px, 100%), 1fr));
  gap: 10px;
}

.rr-tile {
  display: grid;
  gap: 5px;
  align-content: start;
  padding: 12px 14px;
  border-radius: var(--r-inner);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
}

.rr-tile--spending {
  background: var(--glass-expense);
  border-color: color-mix(in srgb, var(--expense) 25%, transparent);
}

.rr-tile-list {
  display: grid;
  gap: 2px;
  font-family: var(--font-display);
  font-size: 18px;
}

.rr-spending-num {
  font-family: var(--font-display);
  font-size: 20px;
}

.rr-tile-empty {
  font-size: 12.5px;
  line-height: 1.4;
}

.rr-section {
  display: grid;
  gap: 8px;
}

.reconciliation-accounts {
  list-style: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 8px;
}

.rr-acc-card {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px 14px;
  flex-wrap: wrap;
  padding: 11px 14px;
  border-radius: var(--r-inner);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
}

.rr-acc-left {
  display: grid;
  gap: 3px;
  min-width: 0;
}

.rr-acc-name-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 14px;
}

.rr-acc-right {
  display: grid;
  justify-items: end;
  gap: 4px;
  margin-left: auto;
}

.rr-acc-val {
  font-family: var(--font-display);
  font-size: 15.5px;
  font-weight: 600;
  color: var(--ink);
}

.rr-acc-missing {
  font-size: 12.5px;
  font-style: italic;
}

.rr-acc-prev {
  font-size: 11.5px;
}

.rr-chip-sm {
  font-size: 11px;
  padding: 2px 8px;
}

.missing-measurements {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
  margin-top: 4px;
}
</style>
