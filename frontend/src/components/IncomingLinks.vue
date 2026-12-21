<script setup lang="ts">
import { ref, watch } from "vue"
import { RouterLink } from "vue-router"
import { isApiFailure } from "@/apihelpers"
import { useCampaignStore } from "@/stores/campaignStore"
import type { ResourceType } from "@/types/resourceTypes"
import { resourceLabels, type IncomingLink, type RelationshipType } from "@/types/tagTypes"
import { getResourceLinks, resourceRoute } from "@/utils/resourceLinks"

const props = defineProps<{ type: ResourceType, id: number }>()
const { selectedCampaignId } = useCampaignStore()
const open = ref(false)
const links = ref<IncomingLink[]>([])
const loading = ref(false)
const failed = ref(false)
const reasons: Record<RelationshipType, string> = {
  associated_with: "Tagged this entry",
  member_of: "Member of this faction",
  located_in: "Located here",
  part_of: "Part of this location",
  based_in: "Based here",
}

let generation = 0
async function load() {
  const request = ++generation
  links.value = []
  failed.value = false
  const campaign = selectedCampaignId.value
  if (!open.value || !campaign) return
  loading.value = true
  const result = await getResourceLinks(campaign, props.type, props.id)
  if (request !== generation) return
  loading.value = false
  if (isApiFailure(result)) failed.value = true
  else links.value = result.incoming
}

watch([open, selectedCampaignId, () => props.type, () => props.id], load)
</script>

<template>
  <details v-if="selectedCampaignId" @toggle="open = ($event.target as HTMLDetailsElement).open">
    <summary>Referenced by</summary>
    <p v-if="loading" role="status">Finding links…</p>
    <div v-else-if="failed" role="alert">
      Could not load references.
      <button type="button" class="secondary" @click="load">Retry</button>
    </div>
    <ul v-else-if="links.length">
      <li v-for="entry in links" :key="[entry.resourceType, entry.resourceId, entry.relationship].join('-')">
        <RouterLink :to="resourceRoute(selectedCampaignId, entry.resourceType, entry.resourceId, entry.parentId)">
          <span>{{ resourceLabels[entry.resourceType] }} · {{ reasons[entry.relationship] }}</span>
          {{ entry.label }}
        </RouterLink>
      </li>
    </ul>
    <p v-else class="empty-text">No visible entries link here yet.</p>
  </details>
</template>

<style scoped>
details {
  margin-top: 1.25rem;
  border-top: 1px solid var(--color-border);
}

summary {
  padding: 0.9rem 0;
  cursor: pointer;
  color: var(--color-accent-soft);
  font-weight: 600;
}

ul {
  margin: 0;
  padding: 0;
  list-style: none;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 14rem), 1fr));
  gap: 0.6rem;
}

a {
  display: block;
  height: 100%;
  padding: 0.65rem 0.85rem;
  border-radius: 0.6rem;
  border: 1px solid var(--color-border);
  background: var(--color-bg-soft);
  color: var(--color-text);
  overflow-wrap: anywhere;
  text-decoration: none;
}

a:hover, a:focus-visible {
  border-color: var(--color-accent);
}

span {
  display: block;
  margin-bottom: 0.2rem;
  color: var(--color-accent-soft);
  font-size: 0.8rem;
}
</style>
