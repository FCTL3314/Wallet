<script setup lang="ts">
import { PhArrowDownLeft, PhChartLineUp, PhWallet } from '@phosphor-icons/vue'
import FormulaStrip from './FormulaStrip.vue'

const highlights = [
  {
    step: '01',
    icon: PhArrowDownLeft,
    title: 'Log income in seconds',
    detail: 'Record salaries, freelance payouts and reimbursements in any currency.',
  },
  {
    step: '02',
    icon: PhWallet,
    title: 'Update balances occasionally',
    detail: 'Snapshot what sits in your bank cards, savings or cash whenever you check.',
  },
  {
    step: '03',
    icon: PhChartLineUp,
    title: 'See real spending & forecasts',
    detail: 'Wallet calculates net change, derived spending, runway and trend projections.',
  },
]
</script>

<template>
  <aside class="auth-showcase" aria-label="How Wallet works">
    <div class="auth-showcase-brand">
      <span class="brand-mark auth-brand-mark" aria-hidden="true">W</span>
      <span class="auth-showcase-name">Wallet</span>
      <span class="chip chip--accent auth-showcase-pill">Zero-receipt tracking</span>
    </div>

    <div class="auth-showcase-copy">
      <h2 class="auth-showcase-heading">Know what you spend without tracking every coffee.</h2>
      <p class="auth-showcase-lead">
        A calm multi-currency finance tracker built around income logs, balance checks and recurring monthly plans.
      </p>
    </div>

    <ol class="auth-steps">
      <li v-for="item in highlights" :key="item.step" class="auth-step">
        <span class="auth-step-icon" aria-hidden="true">
          <component :is="item.icon" :size="18" weight="duotone" />
        </span>
        <div class="auth-step-text">
          <strong>{{ item.title }}</strong>
          <span>{{ item.detail }}</span>
        </div>
      </li>
    </ol>

    <div class="auth-example">
      <FormulaStrip compact caption="The core method" />
      <div class="auth-example-row" aria-hidden="true">
        <div class="auth-example-stat">
          <span class="label">Example month</span>
          <span class="num auth-example-val up">+USD 3,450</span>
          <small>Income</small>
        </div>
        <span class="auth-example-sep">−</span>
        <div class="auth-example-stat">
          <span class="label">Balance Δ</span>
          <span class="num auth-example-val accent">+USD 520</span>
          <small>Saved</small>
        </div>
        <span class="auth-example-sep">=</span>
        <div class="auth-example-stat">
          <span class="label">Derived</span>
          <span class="num auth-example-val down">USD 2,930</span>
          <small>Estimated spent</small>
        </div>
      </div>
    </div>
  </aside>
</template>
