<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, useId } from "vue"

defineProps<{ title: string, wide?: boolean }>()
const emit = defineEmits<{ close: [] }>()
const dialog = ref<HTMLDialogElement | null>(null)
const titleId = useId()
const bodyId = useId()
let opener: HTMLElement | null = null
const pressedOutside = ref(false)

onMounted(() => {
  opener = document.activeElement instanceof HTMLElement ? document.activeElement : null
  dialog.value?.showModal()
})

onBeforeUnmount(() => {
  dialog.value?.close()
  if (opener?.isConnected && document.activeElement !== opener) opener.focus()
})
</script>

<template>
  <Teleport to="body">
    <dialog
      ref="dialog"
      :class="{ wide }"
      :aria-labelledby="titleId"
      :aria-describedby="bodyId"
      @cancel.prevent="emit('close')"
      @pointerdown="pressedOutside = $event.target === dialog"
      @click.self="pressedOutside && emit('close')"
    >
      <article class="popup-panel">
        <header :id="titleId">
          <slot name="header"><h3>{{ title }}</h3></slot>
        </header>
        <section :id="bodyId" class="popup-body">
          <slot />
        </section>
        <footer v-if="$slots.footer">
          <slot name="footer" />
        </footer>
      </article>
    </dialog>
  </Teleport>
</template>

<style scoped>
dialog {
  width: min(calc(100% - 2rem), 32rem);
  max-height: calc(100dvh - 2rem);
  overflow-wrap: anywhere;
  overscroll-behavior: contain;
  padding: 0;
  color: var(--color-text);
  border: 1px solid var(--color-border);
  border-radius: 1rem;
  background: var(--color-bg-panel);
  box-shadow: var(--shadow-soft);
}

dialog.wide { width: min(calc(100% - 1rem), 76rem); }

dialog::backdrop {
  background: rgba(0, 0, 0, 0.65);
}

.popup-panel {
  padding: clamp(1rem, 4vw, 1.5rem);
}

h3 {
  margin: 0;
  font-size: 1.4rem;
}

.popup-body {
  margin-top: 1rem;
}

:slotted(p) {
  margin: 0;
  line-height: 1.5;
}

footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 0.75rem;
  margin-top: 1.5rem;
}
</style>
