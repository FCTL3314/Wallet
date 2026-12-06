<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { PhDotsThreeOutline } from '@phosphor-icons/vue'
import { MOBILE_MORE_NAV_ITEMS, MOBILE_PRIMARY_NAV_ITEMS } from '../router'
import { useNarrowViewport } from '../composables/useNarrowViewport'
import BaseBottomSheet from './BaseBottomSheet.vue'

const route = useRoute()
const sheetOpen = ref(false)
const { isNarrow } = useNarrowViewport()
const currentSecondary = computed(() => MOBILE_MORE_NAV_ITEMS.find((item) => item.path === route.path))
const moreLabel = computed(() => currentSecondary.value ? `More sections, current section: ${currentSecondary.value.label}` : 'More sections')

watch(() => route.fullPath, () => { sheetOpen.value = false })
watch(isNarrow, (narrow) => {
  if (!narrow) sheetOpen.value = false
})
</script>

<template>
  <nav class="bottom-nav" aria-label="Primary navigation">
    <RouterLink
      v-for="item in MOBILE_PRIMARY_NAV_ITEMS"
      :key="item.path"
      :to="item.path"
      class="bottom-nav-item"
      :aria-label="item.label"
    >
      <component :is="item.icon" weight="duotone" :size="21" aria-hidden="true" />
      <span>{{ item.shortLabel }}</span>
    </RouterLink>
    <button
      type="button"
      class="bottom-nav-item"
      :class="{ 'bottom-nav-item--active': currentSecondary || sheetOpen }"
      aria-haspopup="dialog"
      :aria-expanded="sheetOpen"
      :aria-label="moreLabel"
      @click="sheetOpen = true"
    >
      <PhDotsThreeOutline weight="duotone" :size="21" aria-hidden="true" />
      <span>More</span>
    </button>
  </nav>

  <BaseBottomSheet v-model="sheetOpen" title="More sections" :show-done="false">
    <nav class="sheet-nav" aria-label="More sections">
      <RouterLink
        v-for="item in MOBILE_MORE_NAV_ITEMS"
        :key="item.path"
        :to="item.path"
        class="sheet-item"
        @click="sheetOpen = false"
      >
        <component :is="item.icon" weight="duotone" :size="20" aria-hidden="true" />
        <span class="sheet-link-text">
          <span>{{ item.label }}</span>
          <span v-if="item.description" class="sheet-link-description">{{ item.description }}</span>
        </span>
      </RouterLink>
    </nav>
  </BaseBottomSheet>
</template>

<style scoped>
.bottom-nav {
  display: none;
}

@media (max-width: 640px) {
  .bottom-nav {
    display: flex;
    position: fixed;
    bottom: calc(8px + var(--safe-bottom));
    left: calc(12px + var(--safe-left));
    right: calc(12px + var(--safe-right));
    max-width: 420px;
    height: var(--bottom-nav-height);
    margin-inline: auto;
    padding: 4px;
    gap: 1px;
    z-index: 100;
    background: var(--glass-sheen), var(--glass-raised);
    -webkit-backdrop-filter: var(--glass-filter);
    backdrop-filter: var(--glass-filter);
    border: 1px solid var(--glass-edge);
    border-radius: var(--r-pill);
    box-shadow: var(--glass-shadow);
  }
}

.bottom-nav-item {
  flex: 1;
  min-width: min-content;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  padding-inline: 1px;
  border: 1px solid transparent;
  border-radius: var(--r-pill);
  text-decoration: none;
  color: var(--ink-2);
  font-size: 0.65625rem;
  font-weight: 500;
  line-height: 1.2;
  touch-action: manipulation;
  transition: background-color var(--t-fast) var(--ease), color var(--t-fast) var(--ease);
}

.bottom-nav-item span {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bottom-nav-item[aria-current="page"],
.bottom-nav-item--active {
  background: var(--glass-sheen), var(--glass-accent);
  color: var(--accent-ink);
  border-color: var(--glass-edge);
  box-shadow: inset 0 1px 0 var(--glass-glint);
  font-weight: 600;
}

.bottom-nav-item:focus-visible,
.sheet-item:focus-visible {
  outline: 2px solid var(--accent-ink);
  outline-offset: -2px;
}

.sheet-nav {
  display: grid;
  gap: 4px;
}

.sheet-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 12px;
  border-radius: var(--r-inner);
  color: var(--ink);
  text-decoration: none;
  font-size: 15px;
  font-weight: 500;
}

.sheet-item:active { background: var(--glass-selected); }

.sheet-link-text { display: grid; gap: 3px; }

.sheet-link-description {
  color: var(--ink-2);
  font-size: 12px;
  font-weight: 400;
  line-height: 1.4;
}

.sheet-item[aria-current="page"] {
  background: var(--glass-accent);
  color: var(--accent-ink);
}
</style>
