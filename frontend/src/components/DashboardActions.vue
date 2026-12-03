<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { RouterLink } from 'vue-router'
import { PhCaretRight, PhPlus, PhWallet } from '@phosphor-icons/vue'
import { balanceSnapshotsApi } from '../api/balanceSnapshots'
import { useAsync } from '../composables/useAsync'
import { useOnboardingStore } from '../stores/onboarding'
import { useReferencesStore } from '../stores/references'
import { fmtDate, fmtMoney } from '../utils/format'
import BaseCard from './BaseCard.vue'

defineProps<{ empty: boolean }>()
const refs = useReferencesStore()
const canReconcile = computed(() => !refs.loaded || refs.storageAccounts.some(account => account.track_balance))
const onboarding = useOnboardingStore()
const { data: latest, loading, error, execute } = useAsync(async () => (await balanceSnapshotsApi.reconciliation()).data)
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
      <RouterLink to="/references?tab=accounts" class="btn btn--primary">Set up your first account</RouterLink>
      <button type="button" class="btn btn--ghost" @click="onboarding.start()">Setup guide</button>
    </div>
    <template v-else>
      <div class="action-row">
        <RouterLink v-if="canReconcile" to="/balance-snapshots?create=1" class="btn btn--primary">
          <PhWallet :size="16" weight="bold" aria-hidden="true" />Reconcile balances
        </RouterLink>
        <RouterLink to="/transactions?create=1" class="btn" :class="{ 'btn--primary': !canReconcile }">
          <PhPlus :size="15" weight="bold" aria-hidden="true" />Add income
        </RouterLink>
        <RouterLink v-if="!canReconcile" to="/references?tab=accounts" class="btn">Set up balance tracking</RouterLink>
        <button v-if="empty && !latest && !loading && !error" type="button" class="btn btn--ghost" @click="onboarding.start()">Setup guide</button>
      </div>
      <div v-if="latest" class="review">
        <div>
          <span class="label">Latest reconciliation</span>
          <p>
            <time :datetime="latest.date">{{ fmtDate(latest.date) }}</time>
            <span v-if="latest.tracked_count" class="muted"> · {{ latest.recorded_count }} of {{ latest.tracked_count }} tracked accounts recorded</span>
          </p>
          <p v-if="spending" class="review-spending">
            Estimated spending <strong class="num">{{ spending.amount }}</strong>
            <span class="muted"> · <time :datetime="spending.from">{{ fmtDate(spending.from) }}</time> – <time :datetime="spending.to">{{ fmtDate(spending.to) }}</time></span>
          </p>
        </div>
        <div class="review-actions">
          <RouterLink v-if="latest.recorded_count < latest.tracked_count"
            :to="{ path: '/balance-snapshots', query: { review: latest.date, complete: '1' } }" class="btn btn--sm">
            Complete for {{ fmtDate(latest.date) }}
          </RouterLink>
          <RouterLink to="/balance-snapshots?review=latest" class="review-link">
            View reconciliation <PhCaretRight :size="14" weight="bold" aria-hidden="true" />
          </RouterLink>
        </div>
      </div>
      <div v-else-if="error" class="review">
        <span class="muted">Latest reconciliation unavailable.</span>
        <button class="btn btn--sm" type="button" @click="execute">Retry</button>
      </div>
      <p v-else-if="refs.loaded && canReconcile && !loading" class="muted">Record your first balance to start comparing reconciliations.</p>
    </template>
  </BaseCard>
</template>

<style scoped>
.dashboard-actions { display: grid; gap: 14px; }
.action-row, .review, .review-actions { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.review { justify-content: space-between; border-top: 1px solid var(--hairline); padding-top: 12px; }
.review p { margin: 4px 0 0; font-size: 14px; }
.review time { font-weight: 600; }
.review-spending time { font-weight: inherit; }
.review-link { display: inline-flex; gap: 4px; align-items: center; color: var(--accent-ink); font-size: 14px; }
@media (max-width: 640px) {
  .action-row .btn { flex: 1 1 auto; justify-content: center; }
  .review-link { min-height: 44px; }
}
</style>
