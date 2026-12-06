<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { PhArrowRight, PhBookOpen, PhCheckCircle, PhCircle, PhSparkle, PhX } from '@phosphor-icons/vue'
import { useOnboardingStore } from '../stores/onboarding'
import BaseCard from './BaseCard.vue'
import FormulaStrip from './FormulaStrip.vue'

const DISMISS_KEY = 'wallet.getting-started-dismissed'

const props = defineProps<{
  hasAccounts: boolean
  hasBalances: boolean
  hasIncome: boolean
}>()

const emit = defineEmits<{ 'quick-setup': [] }>()

const onboarding = useOnboardingStore()
const dismissed = ref(localStorage.getItem(DISMISS_KEY) === '1')

const steps = computed(() => [
  {
    key: 'account',
    done: props.hasAccounts,
    title: 'Add your first account',
    detail: 'Pick a currency and name a bank, card or cash wallet in one step.',
    action: 'Quick setup',
    to: null as string | null,
  },
  {
    key: 'balance',
    done: props.hasBalances,
    title: 'Record opening balances',
    detail: 'Snapshot what sits in your accounts today as your starting point.',
    action: 'Record balance',
    to: '/balance-snapshots?create=1',
  },
  {
    key: 'income',
    done: props.hasIncome,
    title: 'Log your first income',
    detail: 'Record a salary, freelance payout or reimbursement to start tracking.',
    action: 'Add income',
    to: '/transactions?create=1',
  },
])

const doneCount = computed(() => steps.value.filter(step => step.done).length)
const progressPct = computed(() => Math.round((doneCount.value / steps.value.length) * 100))
const allDone = computed(() => doneCount.value === steps.value.length)
const visible = computed(() => !allDone.value && (!dismissed.value || !props.hasAccounts))

function dismiss() {
  dismissed.value = true
  localStorage.setItem(DISMISS_KEY, '1')
}
</script>

<template>
  <BaseCard v-if="visible" class="gs-card">
    <div class="gs-head">
      <div class="gs-title-wrap">
        <span class="chip chip--accent gs-badge">
          <PhSparkle :size="12" weight="duotone" aria-hidden="true" />
          Getting started · {{ doneCount }} of {{ steps.length }}
        </span>
        <h2 class="gs-heading">
          {{ hasAccounts ? 'Finish setting up your wallet' : 'Welcome to Wallet' }}
        </h2>
        <p class="gs-sub">
          Complete these quick steps so Wallet can calculate your real monthly spending and trends.
        </p>
      </div>
      <div class="gs-head-actions">
        <button type="button" class="btn btn--sm btn--ghost" @click="onboarding.start()">
          <PhBookOpen :size="15" weight="duotone" aria-hidden="true" />
          Guided tour
        </button>
        <button
          v-if="hasAccounts"
          type="button"
          class="icon-btn"
          aria-label="Dismiss setup checklist"
          @click="dismiss"
        >
          <PhX :size="16" weight="bold" aria-hidden="true" />
        </button>
      </div>
    </div>

    <div class="bar bar--good" aria-hidden="true">
      <span :style="{ width: `${progressPct}%` }" />
    </div>

    <ol class="gs-list">
      <li v-for="step in steps" :key="step.key" class="gs-step" :class="{ 'gs-step--done': step.done }">
        <span class="gs-check" aria-hidden="true">
          <PhCheckCircle v-if="step.done" :size="20" weight="fill" />
          <PhCircle v-else :size="20" weight="regular" />
        </span>
        <div class="gs-step-body">
          <strong>{{ step.title }}</strong>
          <span>{{ step.detail }}</span>
        </div>
        <template v-if="!step.done">
          <button
            v-if="step.to === null"
            type="button"
            class="btn btn--sm btn--primary"
            @click="emit('quick-setup')"
          >
            {{ step.action }}
            <PhArrowRight :size="13" weight="bold" aria-hidden="true" />
          </button>
          <RouterLink
            v-else-if="hasAccounts"
            :to="step.to"
            class="btn btn--sm"
          >
            {{ step.action }}
            <PhArrowRight :size="13" weight="bold" aria-hidden="true" />
          </RouterLink>
          <span v-else class="chip">After step 1</span>
        </template>
      </li>
    </ol>

    <FormulaStrip compact />
  </BaseCard>
</template>

<style scoped>
.gs-card {
  display: grid;
  gap: 16px;
  background-image: var(--glass-hero-art), radial-gradient(ellipse at top right, var(--glass-accent), transparent 72%);
}

.gs-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.gs-title-wrap {
  display: grid;
  gap: 6px;
}

.gs-badge {
  width: fit-content;
  font-size: 11.5px;
}

.gs-heading {
  font-family: var(--font-display);
  font-size: 22px;
  font-weight: 600;
  letter-spacing: -0.02em;
  margin: 0;
  color: var(--ink);
}

.gs-sub {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink-2);
  line-height: 1.45;
}

.gs-head-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.gs-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 10px;
}

.gs-step {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: var(--r-inner);
  background: var(--glass-panel);
  border: 1px solid var(--hairline);
  flex-wrap: wrap;
}

.gs-step--done {
  opacity: 0.72;
  background: var(--glass-control);
}

.gs-check {
  color: var(--ink-4);
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.gs-step--done .gs-check {
  color: var(--income-ink);
}

.gs-step-body {
  flex: 1 1 200px;
  display: grid;
  gap: 2px;
  min-width: 0;
}

.gs-step-body strong {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}

.gs-step--done .gs-step-body strong {
  text-decoration: line-through;
}

.gs-step-body span {
  font-size: 12.5px;
  color: var(--ink-2);
}
</style>
