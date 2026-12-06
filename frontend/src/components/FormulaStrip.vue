<script setup lang="ts">
import { PhArrowDownLeft, PhEquals, PhMinus, PhScales, PhSparkle, PhX } from '@phosphor-icons/vue'

withDefaults(defineProps<{
  compact?: boolean
  dismissible?: boolean
  caption?: string
}>(), {
  compact: false,
  dismissible: false,
  caption: 'How spending is calculated',
})

const emit = defineEmits<{ dismiss: [] }>()
</script>

<template>
  <div class="formula-strip" :class="{ 'formula-strip--compact': compact }">
    <div class="formula-head">
      <span class="label formula-caption">
        <PhSparkle :size="12" weight="duotone" aria-hidden="true" />
        {{ caption }}
      </span>
      <button
        v-if="dismissible"
        type="button"
        class="formula-dismiss"
        aria-label="Hide explanation"
        @click="emit('dismiss')"
      >
        <PhX :size="14" weight="bold" aria-hidden="true" />
      </button>
    </div>
    <div class="formula-equation" role="note" aria-label="Income minus balance change equals estimated spending">
      <span class="formula-node formula-node--income">
        <PhArrowDownLeft :size="13" weight="bold" aria-hidden="true" />
        <span>Income logged</span>
      </span>
      <PhMinus class="formula-op" :size="13" weight="bold" aria-hidden="true" />
      <span class="formula-node formula-node--balance">
        <PhScales :size="13" weight="bold" aria-hidden="true" />
        <span>Balance change</span>
      </span>
      <PhEquals class="formula-op" :size="13" weight="bold" aria-hidden="true" />
      <span class="formula-node formula-node--spending">
        <span>Estimated spending</span>
      </span>
    </div>
    <p v-if="!compact" class="formula-sub">
      No need to enter every receipt. Log your income, check account balances occasionally, and Wallet derives what you spent.
    </p>
  </div>
</template>

<style scoped>
.formula-strip {
  display: grid;
  gap: 10px;
  padding: 14px 18px;
  border-radius: var(--r-inner);
  background: var(--glass-control);
  border: 1px solid var(--hairline);
}

.formula-strip--compact {
  padding: 12px 14px;
  gap: 8px;
}

.formula-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.formula-caption {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--accent-ink);
}

.formula-dismiss {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: var(--r-pill);
  color: var(--ink-3);
  transition: background var(--t-fast) var(--ease), color var(--t-fast) var(--ease);
}

@media (hover: hover) {
  .formula-dismiss:hover {
    background: var(--glass-selected);
    color: var(--ink);
  }
}

.formula-equation {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
}

.formula-node {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 11px;
  border-radius: var(--r-pill);
  font-size: 12.5px;
  font-weight: 600;
  border: 1px solid transparent;
}

.formula-node--income {
  background: var(--glass-income);
  color: var(--income-ink);
}

.formula-node--balance {
  background: var(--glass-accent);
  color: var(--accent-ink);
}

.formula-node--spending {
  background: var(--glass-expense);
  color: var(--expense-ink);
}

.formula-op {
  color: var(--ink-3);
  flex-shrink: 0;
}

.formula-sub {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
  color: var(--ink-2);
}
</style>
