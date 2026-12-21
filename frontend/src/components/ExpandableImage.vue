<script setup lang="ts">
import { ref } from "vue"
import ImageViewer from "@/components/ImageViewer.vue"

defineProps<{ src: string, alt: string }>()
const open = ref(false)
</script>

<template>
  <button type="button" class="expand-image" :aria-label="`Enlarge ${alt}`" @click="open = true">
    <img :src="src" :alt="alt" />
    <ImageViewer v-if="open" :src="src" :title="alt" @close="open = false" />
  </button>
</template>

<style scoped>
.expand-image {
  display: block;
  padding: 0;
  overflow: hidden;
  cursor: zoom-in;
  background: transparent;
  border: none;
}
img { display: block; width: 100%; height: 100%; max-height: inherit; object-fit: cover; }
</style>
