<script setup lang="ts">
defineProps<{ label: string }>()
</script>

<template>
  <div role="status" class="operation-status">
    <template v-if="label">
      {{ label }}
      <progress :aria-label="label" />
    </template>
  </div>
</template>

<style scoped>
.operation-status:empty {
  display: none;
}

.operation-status {
  position: fixed;
  bottom: 1rem;
  right: 1rem;
  max-width: calc(100% - 2rem);
  z-index: 9;
  pointer-events: none;
  border: 1px solid var(--color-border);
  box-shadow: var(--shadow-soft);
  display: grid;
  gap: 0.45rem;
  padding: 0.85rem 1rem;
  background: var(--color-bg-panel);
  color: var(--color-accent-soft);
  border-radius: 0.6rem;
}

progress {
  accent-color: var(--color-accent);
  width: 100%;
}
</style>
