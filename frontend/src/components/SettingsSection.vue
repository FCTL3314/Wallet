<script setup lang="ts" generic="T extends { id: number }">
import BaseCard from './BaseCard.vue'
import BaseButton from './BaseButton.vue'

withDefaults(defineProps<{
  title: string
  addLabel: string
  items: T[]
  addDisabled?: boolean
  addLoading?: boolean
  addHint?: string
  nextAction?: { to: string; label: string } | null
}>(), {
  addDisabled: false,
  addLoading: false,
  addHint: '',
})

const emit = defineEmits<{ add: [] }>()
</script>

<template>
  <BaseCard :title="title">
    <form v-if="$slots['add-form']" class="settings-item-row" @submit.prevent="emit('add')">
      <slot name="add-form" />
      <BaseButton
        variant="primary"
        size="sm"
        type="submit"
        :disabled="addDisabled"
        :loading="addLoading"
        :title="addDisabled && addHint ? addHint : undefined"
      >
        {{ addLabel }}
      </BaseButton>
    </form>
    <p v-if="addDisabled && addHint" class="settings-add-hint">{{ addHint }}</p>
    <TransitionGroup tag="div" name="settings-item">
      <div v-for="item in items" :key="item.id" class="settings-item">
        <slot :item="item" />
      </div>
    </TransitionGroup>
    <RouterLink v-if="nextAction" class="btn btn--sm setup-link" :to="nextAction.to">{{ nextAction.label }} <span aria-hidden="true">→</span></RouterLink>
  </BaseCard>
</template>

<style scoped>
.settings-add-hint {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--ink-3);
}
</style>
