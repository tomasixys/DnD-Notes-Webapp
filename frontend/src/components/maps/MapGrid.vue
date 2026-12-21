<script setup lang="ts">
import { RouterLink } from "vue-router"
import { apiUrl } from "@/apihelpers"
import type { LinkedMap } from "@/types/maps"

defineProps<{ campaign: number, maps: LinkedMap[] }>()
</script>

<template>
  <div class="map-grid">
    <RouterLink v-for="item in maps" :key="item.id"
      :to="{ name: 'Maps', params: { mapId: item.id }, query: { campaign } }">
      <img :src="`${apiUrl}campaigns/${campaign}/maps/${item.id}/image?thumbnail=true&v=${item.revision}`"
        alt="" loading="lazy" decoding="async" />
      <small>{{ item.category }}</small>
      <strong>{{ item.name }}</strong>
    </RouterLink>
  </div>
</template>

<style scoped>
.map-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 14rem), 1fr));
  gap: 1rem;
}
a {
  display: grid;
  align-content: start;
  gap: .4rem;
  overflow-wrap: anywhere;
  padding: .6rem;
  text-decoration: none;
  color: var(--color-text);
  background: var(--color-bg-soft);
  border: 1px solid var(--color-border);
  border-radius: .8rem;
}
a:hover, a:focus-visible { border-color: var(--color-accent); }
img { width: 100%; aspect-ratio: 3 / 2; object-fit: cover; border-radius: .45rem; }
small { color: var(--color-text-muted); }
</style>
