<script setup lang="ts">
import { computed, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { storeToRefs } from 'pinia'
import { PhCaretRight, PhChartLine, PhClock, PhShieldCheck, PhSliders } from '@phosphor-icons/vue'
import { analyticsApi } from '../api/analytics'
import { currenciesApi } from '../api/references'
import { useAsync } from '../composables/useAsync'
import { usePreferredCurrency } from '../composables/useConversionTarget'
import { heroDigits } from '../features/analytics/model/hero'
import {
  convertCurrencyTotals,
  daysSince,
  formatFreshness,
  runwayMonths,
} from '../features/dashboard/model/overview'
import { useReferencesStore } from '../stores/references'
import { fmtMoney } from '../utils/format'
import BaseCard from './BaseCard.vue'
import BaseHint from './BaseHint.vue'

const props = defineProps<{ today: string }>()
const emit = defineEmits<{ 'balances-loaded': [count: number] }>()

const refs = useReferencesStore()
const { currencies, storageAccounts, loaded: refsLoaded } = storeToRefs(refs)
const baseCurrency = usePreferredCurrency()

const { data, loading, error, execute } = useAsync(async () => {
  const target = baseCurrency.value || undefined
  const [breakdownRes, ratesRes, planRes] = await Promise.all([
    analyticsApi.balanceBreakdown(),
    target ? currenciesApi.ratesAll(target) : Promise.resolve({ data: {} }),
    analyticsApi.expenseTemplate(target ? { convert_to: target } : undefined).catch(() => ({ data: null })),
  ])
  return {
    breakdown: breakdownRes.data,
    rates: ratesRes.data,
    plan: planRes.data,
  }
}, { keepPreviousData: true })

watch([refsLoaded, baseCurrency], ([ready]) => {
  if (ready && storageAccounts.value.length) execute()
  else if (ready) emit('balances-loaded', 0)
}, { immediate: true })

watch(() => data.value?.breakdown.accounts.length, (count) => {
  if (typeof count === 'number') emit('balances-loaded', count)
})

const hasAccounts = computed(() => storageAccounts.value.length > 0)
const accounts = computed(() => data.value?.breakdown.accounts ?? [])
const hasBalances = computed(() => accounts.value.length > 0)

const converted = computed(() =>
  convertCurrencyTotals(
    data.value?.breakdown.totals ?? {},
    currencies.value,
    data.value?.rates ?? {},
    baseCurrency.value,
  ),
)

const totalParts = computed(() => (converted.value.total === null ? null : heroDigits(converted.value.total)))
const showMultipleCurrencies = computed(() => converted.value.shares.length > 1)

const latestDate = computed(() => {
  let max = ''
  for (const item of accounts.value) {
    if (item.latest_snapshot_date > max) max = item.latest_snapshot_date
  }
  return max || null
})

const latestAge = computed(() => (latestDate.value ? daysSince(latestDate.value, props.today) : null))
const isStaleCheck = computed(() => latestAge.value !== null && latestAge.value >= 25)

const activeAccounts = computed(() =>
  accounts.value
    .filter(item => item.latest_snapshot_amount !== 0)
    .sort((a, b) => b.latest_snapshot_date.localeCompare(a.latest_snapshot_date)),
)

const zeroAccountCount = computed(() => accounts.value.length - activeAccounts.value.length)

const untrackedSnapshotCount = computed(() => {
  const measuredIds = new Set(accounts.value.map(item => item.account_id))
  return storageAccounts.value.filter(acc => acc.track_balance && !measuredIds.has(acc.id)).length
})

const planTotal = computed(() => data.value?.plan?.total ?? null)
const runway = computed(() => runwayMonths(converted.value.total, planTotal.value))
const runwayLabel = computed(() => (runway.value === null ? null : `${runway.value.toFixed(1)} mo`))
const runwayHint = computed(() => {
  if (planTotal.value === null || !baseCurrency.value) return ''
  return `Estimated from your current tracked balance divided by your baseline monthly budget (${fmtMoney(planTotal.value, baseCurrency.value)}/mo).`
})
</script>

<template>
  <BaseCard v-if="hasAccounts && error" role="alert">
    <div class="row-between">
      <span>Could not load current balances.</span>
      <button type="button" class="btn btn--sm" @click="execute">Retry</button>
    </div>
  </BaseCard>

  <div v-else-if="hasAccounts && (loading && !data)" class="card wealth-skeleton" role="status" aria-label="Loading balance overview">
    <div class="skeleton-cell" style="width: 140px" />
    <div class="skeleton-cell wealth-skeleton-num" style="width: 260px" />
    <div class="skeleton-cell" style="width: 100%; height: 10px" />
  </div>

  <section v-else-if="hasAccounts && hasBalances" class="card hero wealth-card" aria-label="Tracked balance overview">
    <div class="hero-main">
      <div class="hero-label">
        <span class="label">{{ converted.missing.length ? 'Partial tracked balance' : 'Total tracked balance' }}</span>
        <span
          v-if="latestDate"
          class="chip wealth-age"
          :class="isStaleCheck ? 'chip--warn' : 'chip--accent'"
        >
          <PhClock :size="12" weight="bold" aria-hidden="true" />
          Updated {{ formatFreshness(latestDate, today) }}
        </span>
      </div>

      <div class="hero-number">
        <span class="ccy">{{ baseCurrency }}</span>
        <span v-if="totalParts" class="hero-digits">
          {{ totalParts.sign }}{{ totalParts.whole }}<span class="cents">.{{ totalParts.cents }}</span>
        </span>
        <span v-else class="muted">—</span>
      </div>

      <div v-if="converted.shares.length" class="wealth-alloc">
        <div v-if="showMultipleCurrencies" class="alloc-bar" aria-hidden="true">
          <span
            v-for="share in converted.shares"
            :key="share.code"
            class="alloc-seg"
            :style="{ width: `${share.pct}%`, background: share.color }"
          />
        </div>
        <div class="alloc-legend">
          <span v-for="share in converted.shares" :key="share.code" class="alloc-item">
            <span v-if="showMultipleCurrencies" class="dot" :style="{ background: share.color }" />
            <strong class="num">{{ fmtMoney(share.native, share.code) }}</strong>
            <span v-if="showMultipleCurrencies" class="muted">{{ Math.round(share.pct) }}%</span>
          </span>
        </div>
      </div>

      <p v-if="converted.missing.length" class="muted wealth-missing">
        Missing rate for {{ converted.missing.join(', ') }}.
        <RouterLink to="/references?tab=currencies" class="wealth-link">Set rates</RouterLink>
      </p>

      <div class="hero-actions row">
        <RouterLink to="/analytics" class="btn btn--sm">
          <PhChartLine :size="15" weight="duotone" aria-hidden="true" />
          Analytics &amp; forecast
        </RouterLink>
        <RouterLink to="/balance-snapshots" class="btn btn--sm btn--ghost">
          Balance history
          <PhCaretRight :size="13" weight="bold" aria-hidden="true" />
        </RouterLink>
      </div>
    </div>

    <div class="hero-side wealth-side">
      <div class="wealth-side-block">
        <div class="label">Active balances</div>
        <ul v-if="activeAccounts.length" class="wealth-accounts">
          <li v-for="item in activeAccounts.slice(0, 4)" :key="item.account_id">
            <div class="wealth-acc-meta">
              <span class="wealth-acc-name">{{ item.account_label }}</span>
              <small class="muted">{{ formatFreshness(item.latest_snapshot_date, today) }}</small>
            </div>
            <span class="num wealth-acc-amt">{{ fmtMoney(item.latest_snapshot_amount, item.currency) }}</span>
          </li>
        </ul>
        <p v-else class="muted wealth-note">All recorded balances are currently zero.</p>
        <small v-if="zeroAccountCount > 0 || activeAccounts.length > 4" class="muted wealth-extra">
          <template v-if="activeAccounts.length > 4">+{{ activeAccounts.length - 4 }} more</template>
          <template v-if="activeAccounts.length > 4 && zeroAccountCount > 0"> · </template>
          <template v-if="zeroAccountCount > 0">{{ zeroAccountCount }} at zero</template>
        </small>
      </div>

      <hr class="divider" />

      <div class="wealth-side-block">
        <div class="wealth-runway-head">
          <span class="label wealth-runway-label">
            <PhShieldCheck :size="13" weight="duotone" aria-hidden="true" />
            Baseline runway
          </span>
          <BaseHint v-if="runwayHint" :text="runwayHint" label="About baseline runway" />
        </div>
        <template v-if="runwayLabel && planTotal !== null">
          <div class="wealth-runway-val num">{{ runwayLabel }}</div>
          <small class="muted">at {{ fmtMoney(planTotal, baseCurrency) }}/mo planned baseline</small>
        </template>
        <template v-else>
          <RouterLink to="/expenses" class="wealth-link wealth-plan-cta">
            Set monthly baseline budget <PhCaretRight :size="12" weight="bold" aria-hidden="true" />
          </RouterLink>
        </template>
      </div>

      <RouterLink
        v-if="untrackedSnapshotCount > 0"
        to="/references?tab=accounts"
        class="wealth-tip"
      >
        <PhSliders :size="14" weight="duotone" aria-hidden="true" />
        <span>
          {{ untrackedSnapshotCount }} tracked {{ untrackedSnapshotCount === 1 ? 'account has' : 'accounts have' }} no balance yet — switch to income-only if unused for savings.
        </span>
      </RouterLink>
    </div>
  </section>
</template>

<style scoped>
.wealth-skeleton {
  display: grid;
  gap: 14px;
  padding: 28px;
}

.wealth-skeleton-num {
  height: 52px;
  border-radius: 12px;
}

.wealth-age {
  font-size: 11.5px;
  padding: 3px 9px;
}

.wealth-alloc {
  display: grid;
  gap: 10px;
  margin-top: 8px;
  max-width: 520px;
}

.wealth-missing {
  font-size: 12.5px;
  margin: 4px 0 0;
}

.wealth-link {
  color: var(--accent-ink);
  font-weight: 600;
  text-decoration: none;
}

@media (hover: hover) {
  .wealth-link:hover {
    text-decoration: underline;
  }
}

.wealth-side {
  justify-content: space-between;
  gap: 16px;
}

.wealth-side-block {
  display: grid;
  gap: 8px;
}

.wealth-accounts {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 8px;
}

.wealth-accounts li {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 10px;
  font-size: 13.5px;
}

.wealth-acc-meta {
  display: flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
  flex-wrap: wrap;
}

.wealth-acc-name {
  font-weight: 500;
  color: var(--ink);
  overflow-wrap: anywhere;
}

.wealth-acc-amt {
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
}

.wealth-extra,
.wealth-note {
  font-size: 12px;
  margin: 0;
}

.wealth-runway-head {
  display: flex;
  align-items: center;
  gap: 5px;
}

.wealth-runway-label {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.wealth-runway-val {
  font-family: var(--font-display);
  font-size: 26px;
  font-weight: 600;
  letter-spacing: -0.02em;
  line-height: 1.1;
  color: var(--accent-ink);
}

.wealth-plan-cta {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
}

.wealth-tip {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 10px 12px;
  border-radius: var(--r-inner);
  background: var(--glass-panel);
  border: 1px solid var(--hairline);
  font-size: 12px;
  line-height: 1.45;
  color: var(--ink-2);
  text-decoration: none;
  transition: border-color var(--t-fast) var(--ease), color var(--t-fast) var(--ease);
}

.wealth-tip svg {
  color: var(--accent-ink);
  flex-shrink: 0;
  margin-top: 2px;
}

@media (hover: hover) {
  .wealth-tip:hover {
    border-color: var(--accent);
    color: var(--ink);
  }
}
</style>
