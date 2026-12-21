<script setup lang="ts">
import { ref, watch } from "vue"
import Popup from "@/components/Popup.vue"

const props = defineProps<{ title: string, src: string, navigable?: boolean }>()
const emit = defineEmits<{ close: [], step: [delta: number] }>()
const zoom = ref(false)
const failed = ref(false)
watch(() => props.src, () => {
  zoom.value = false
  failed.value = false
})
</script>

<template>
  <Popup wide :title="title" @close="emit('close')">
    <p v-if="failed" role="alert">This image could not be loaded.</p>
    <div v-else :key="src" class="image-stage" :class="{ zoom }">
      <img :src="src" :alt="title" @error="failed = true" />
    </div>
    <slot />
    <template #footer>
      <button v-if="navigable" type="button" class="secondary" @click="emit('step', -1)">Previous</button>
      <button v-if="navigable" type="button" class="secondary" @click="emit('step', 1)">Next</button>
      <button v-if="!failed" type="button" class="secondary" @click="zoom = !zoom">
        {{ zoom ? "Fit image" : "Actual size" }}
      </button>
      <button type="button" autofocus @click="emit('close')">Close</button>
    </template>
  </Popup>
</template>

<style scoped>
.image-stage {
  max-height: 65dvh;
  overflow: auto;
  background: var(--color-bg-soft);
  border-radius: .6rem;
}
.image-stage img {
  display: block;
  margin: auto;
  max-width: 100%;
  max-height: 65dvh;
}
.zoom img { max-width: none; max-height: none; }
</style>
