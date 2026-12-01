<script lang="ts">
const FOCUSABLE_SELECTOR = [
  'a[href]',
  'button:not([disabled])',
  'input:not([disabled]):not([type="hidden"])',
  'select:not([disabled])',
  'textarea:not([disabled])',
  '[tabindex]:not([tabindex="-1"])',
].join(', ')
</script>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, useId, useTemplateRef, watch } from 'vue'
import { PhX } from '@phosphor-icons/vue'

withDefaults(defineProps<{
  title: string
  closeLabel?: string
  doneDisabled?: boolean
  showDone?: boolean
}>(), {
  closeLabel: 'Done',
  showDone: true,
})

const open = defineModel<boolean>({ required: true })

const titleId = useId()
const panel = useTemplateRef<HTMLElement>('panel')

let opener: HTMLElement | null = null
let overlayPressed = false
let previousBodyOverflow: string | null = null

function focusableItems(): HTMLElement[] {
  const root = panel.value
  if (!root) return []
  return Array.from(root.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR))
    .filter((el) => el.getClientRects().length > 0)
}

function trapFocus(event: KeyboardEvent) {
  const root = panel.value
  if (!root) return
  const items = focusableItems()
  const first = items[0]
  const last = items[items.length - 1]
  if (!first || !last) {
    event.preventDefault()
    return
  }
  const active = document.activeElement
  const inside = active instanceof HTMLElement && root.contains(active)
  if (event.shiftKey) {
    if (!inside || active === first) {
      event.preventDefault()
      last.focus()
    }
  } else if (!inside || active === last) {
    event.preventDefault()
    first.focus()
  }
}

function onKeydown(event: KeyboardEvent) {
  if (!open.value) return
  if (event.key === 'Escape') {
    const active = document.activeElement
    if (active instanceof HTMLElement && active.closest('[data-confirm-pending]')) return
    event.preventDefault()
    event.stopPropagation()
    close()
    return
  }
  if (event.key === 'Tab') trapFocus(event)
}

function close() {
  open.value = false
}

function onOverlayMousedown(event: MouseEvent) {
  overlayPressed = event.target === event.currentTarget
}

function onOverlayClick(event: MouseEvent) {
  if (!overlayPressed || event.target !== event.currentTarget) return
  overlayPressed = false
  close()
}

function lockScroll() {
  if (previousBodyOverflow !== null) return
  previousBodyOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
}

function unlockScroll() {
  if (previousBodyOverflow === null) return
  document.body.style.overflow = previousBodyOverflow
  previousBodyOverflow = null
}

function detach() {
  document.removeEventListener('keydown', onKeydown, true)
  overlayPressed = false
  unlockScroll()
}

function restoreFocus() {
  const target = opener
  opener = null
  if (target?.isConnected) target.focus()
}

watch(open, async (visible) => {
  if (visible) {
    opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
    document.addEventListener('keydown', onKeydown, true)
    lockScroll()
    await nextTick()
    const items = focusableItems()
    const target = items.find((el) => !el.hasAttribute('data-sheet-close')) ?? items[0]
    if (target) target.focus()
    else panel.value?.focus()
  } else {
    detach()
    restoreFocus()
  }
}, { immediate: true })

onBeforeUnmount(detach)
</script>

<template>
  <Teleport to="body">
    <Transition name="bottom-sheet">
      <div
        v-if="open"
        class="bottom-sheet-overlay"
        @mousedown="onOverlayMousedown"
        @click="onOverlayClick"
      >
        <div
          ref="panel"
          class="bottom-sheet"
          role="dialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          tabindex="-1"
        >
          <header class="bottom-sheet-head">
            <h2 :id="titleId" class="bottom-sheet-title">{{ title }}</h2>
            <button
              type="button"
              class="bottom-sheet-dismiss"
              aria-label="Close"
              data-sheet-close
              @click="close"
            >
              <PhX :size="16" weight="bold" />
            </button>
          </header>
          <div class="bottom-sheet-body">
            <slot />
          </div>
          <div v-if="showDone" class="bottom-sheet-foot">
            <button type="button" class="btn btn--primary bottom-sheet-done" :disabled="doneDisabled" @click="close">
              {{ closeLabel }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.bottom-sheet-overlay {
  position: fixed;
  inset: 0;
  z-index: 200;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(28, 29, 26, 0.45);
}

.bottom-sheet {
  width: min(760px, calc(100vw - 48px - var(--safe-left) - var(--safe-right)));
  max-height: 88vh;
  max-height: 88dvh;
  display: flex;
  flex-direction: column;
  background: var(--glass-raised);
  background-image: var(--glass-sheen);
  border: 1px solid var(--glass-edge);
  border-radius: var(--r-card);
  box-shadow: var(--glass-shadow);
  -webkit-backdrop-filter: var(--glass-filter);
  backdrop-filter: var(--glass-filter);
  padding: 16px 24px 24px;
  outline: none;
}

.bottom-sheet-head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 0 10px;
  flex: 0 0 auto;
}

.bottom-sheet-title {
  flex: 1;
  min-width: 0;
  margin: 0;
  font-family: var(--font-display);
  font-size: 18px;
  font-weight: 600;
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.bottom-sheet-dismiss {
  flex: 0 0 auto;
  width: 44px;
  height: 44px;
  display: grid;
  place-items: center;
  border-radius: var(--r-pill);
  border: 1px solid var(--glass-edge);
  background: var(--glass-control);
  color: var(--ink-2);
  cursor: pointer;
  touch-action: manipulation;
  transition: background var(--t-fast) var(--ease), color var(--t-fast) var(--ease);
}

.bottom-sheet-dismiss:focus-visible {
  outline: none;
  box-shadow: var(--focus-ring);
}

.bottom-sheet-body {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  -webkit-overflow-scrolling: touch;
}

.bottom-sheet-foot {
  flex: 0 0 auto;
  padding-top: 14px;
}

.bottom-sheet-done {
  width: 100%;
  justify-content: center;
}

@media (hover: hover) {
  .bottom-sheet-dismiss:hover {
    background: var(--glass-selected);
    color: var(--ink);
  }
}

.bottom-sheet-enter-active,
.bottom-sheet-leave-active {
  transition: opacity var(--t-med) var(--ease);
}

.bottom-sheet-enter-active .bottom-sheet,
.bottom-sheet-leave-active .bottom-sheet {
  transition: transform var(--t-med) var(--ease-out);
}

.bottom-sheet-enter-from,
.bottom-sheet-leave-to {
  opacity: 0;
}

.bottom-sheet-enter-from .bottom-sheet,
.bottom-sheet-leave-to .bottom-sheet {
  transform: translateY(8px) scale(.98);
}

@media (max-width: 640px) {
  .bottom-sheet-overlay { align-items: flex-end; }
  .bottom-sheet {
    width: 100%;
    border-bottom: 0;
    border-radius: var(--r-card) var(--r-card) 0 0;
    padding: 10px calc(16px + var(--safe-right)) calc(16px + var(--safe-bottom)) calc(16px + var(--safe-left));
  }
  .bottom-sheet-enter-from .bottom-sheet, .bottom-sheet-leave-to .bottom-sheet { transform: translateY(100%); }
}

@media (prefers-reduced-motion: reduce) {
  .bottom-sheet-enter-active .bottom-sheet,
  .bottom-sheet-leave-active .bottom-sheet {
    transition: none;
  }
}
</style>
