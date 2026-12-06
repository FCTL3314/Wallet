<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import { PhCaretRight, PhCheckCircle, PhPlus, PhSparkle, PhWallet, PhWarningCircle } from '@phosphor-icons/vue'
import { balanceSnapshotsApi } from '../api/balanceSnapshots'
import { useAsync } from '../composables/useAsync'
import { useOnboardingStore } from '../stores/onboarding'
import { useReferencesStore } from '../stores/references'
import { fmtDate, fmtMoney } from '../utils/format'
import BaseCard from './BaseCard.vue'

defineProps<{ empty: boolean }>()
const emit = defineEmits<{ 'quick-setup': [] }>()

const refs = useReferencesStore()
const canReconcile = computed(() => !refs.loaded || refs.storageAccounts.some(account => account.track_balance))
const onboarding = useOnboardingStore()
const { data: latest, loading, error, execute } = useAsync(async () => (await balanceSnapshotsApi.reconciliation()).data)

const isComplete = computed(() =>
  !!latest.value && latest.value.tracked_count > 0 && latest.value.recorded_count >= latest.value.tracked_count,
)

const spending = computed(() => {
  const report = latest.value
  if (!report?.previous_date || !report.reporting_currency || report.estimated_spending == null ||
    !report.tracked_count || report.comparable_count !== report.tracked_count) return null
  return {
    amount: fmtMoney(report.estimated_spending, report.reporting_currency),
    from: report.previous_date,
    to: report.date,
  }
})

onMounted(execute)
</script>

<template>
  <BaseCard class="dashboard-actions">
    <div v-if="refs.loaded && !refs.storageAccounts.length" class="action-row">
      <button type="button" class="btn btn--primary" @click="emit('quick-setup')">
        <PhSparkle :size="16" weight="duotone" aria-hidden="true" />
        Quick setup (1 step)
      </button>
      <RouterLink to="/references?tab=accounts" class="btn">Set up your first account</RouterLink>
      <button type="button" class="btn btn--ghost" @click="onboarding.start()">Setup guide</button>
    </div>
    <template v-else>
      <div class="action-row">
        <RouterLink v-if="canReconcile" to="/balance-snapshots?create=1" class="btn btn--primary">
          <PhWallet :size="16" weight="bold" aria-hidden="true" />Update balances
        </RouterLink>
        <RouterLink to="/transactions?create=1" class="btn" :class="{ 'btn--primary': !canReconcile }">
          <PhPlus :size="15" weight="bold" aria-hidden="true" />Add income
        </RouterLink>
        <RouterLink v-if="!canReconcile" to="/references?tab=accounts" class="btn">Set up balance tracking</RouterLink>
        <button v-if="empty && !latest && !loading && !error" type="button" class="btn btn--ghost" @click="onboarding.start()">Setup guide</button>
      </div>
      <div v-if="latest" class="review">
        <div class="review-info">
          <div class="review-title-row">
            <span class="label">Latest balance check</span>
            <span
              v-if="latest.tracked_count"
              class="chip review-pill"
              :class="isComplete ? 'chip--income' : 'chip--warn'"
            >
              <PhCheckCircle v-if="isComplete" :size="12" weight="fill" aria-hidden="true" />
              <PhWarningCircle v-else :size="12" weight="fill" aria-hidden="true" />
              {{ latest.recorded_count }} of {{ latest.tracked_count }} tracked accounts recorded
            </span>
          </div>
          <p class="review-date">
            <time :datetime="latest.date">{{ fmtDate(latest.date) }}</time>
          </p>
          <p v-if="spending" class="review-spending">
            Estimated spending <strong class="num">{{ spending.amount }}</strong>
            <span class="muted"> · <time :datetime="spending.from">{{ fmtDate(spending.from) }}</time> – <time :datetime="spending.to">{{ fmtDate(spending.to) }}</time></span>
          </p>
          <p v-else-if="latest.tracked_count && latest.recorded_count < latest.tracked_count" class="review-hint muted">
            Tip: switch spending-only accounts to income-only in Accounts &amp; currencies for cleaner check-ins.
          </p>
        </div>
        <div class="review-actions">
          <RouterLink
            v-if="latest.recorded_count < latest.tracked_count"
            :to="{ path: '/balance-snapshots', query: { review: latest.date, complete: '1' } }"
            class="btn btn--sm"
          >
            Complete for {{ fmtDate(latest.date) }}
          </RouterLink>
          <RouterLink to="/balance-snapshots?review=latest" class="review-link">
            View details <PhCaretRight :size="14" weight="bold" aria-hidden="true" />
          </RouterLink>
        </div>
      </div>
      <div v-else-if="error" class="review">
        <span class="muted">Latest balance check unavailable.</span>
        <button class="btn btn--sm" type="button" @click="execute">Retry</button>
      </div>
      <p v-else-if="refs.loaded && canReconcile && !loading" class="muted review-empty">
        Record your first balance to start tracking savings and calculating monthly spending.
      </p>
    </template>
  </BaseCard>
</template>

<style scoped>
.dashboard-actions { display: grid; gap: 16px; }
.action-row, .review, .review-actions, .review-title-row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.review {
  justify-content: space-between;
  border-top: 1px solid var(--hairline);
  padding-top: 14px;
}
.review-info { display: grid; gap: 4px; min-width: 0; }
.review-pill { font-size: 11.5px; padding: 2px 9px; }
.review p { margin: 0; font-size: 14px; }
.review-date time { font-weight: 600; font-family: var(--font-display); font-size: 16px; }
.review-spending {
  margin-top: 4px !important;
  padding: 6px 12px;
  border-radius: var(--r-chip);
  background: var(--glass-expense);
  color: var(--expense-ink);
  width: fit-content;
}
.review-spending time { font-weight: inherit; }
.review-hint,
.review-empty { font-size: 12.5px !important; margin: 0; line-height: 1.45; }
.review-link {
  display: inline-flex;
  gap: 4px;
  align-items: center;
  color: var(--accent-ink);
  font-size: 13.5px;
  font-weight: 600;
  text-decoration: none;
}
@media (hover: hover) {
  .review-link:hover { text-decoration: underline; }
}
@media (max-width: 640px) {
  .action-row .btn { flex: 1 1 auto; justify-content: center; }
  .review-link { min-height: 44px; }
}
</style>
