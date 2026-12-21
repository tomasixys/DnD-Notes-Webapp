<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue"
import { RouterLink, useRoute, useRouter } from "vue-router"
import { apiUrl, DeleteAPI, GetAPI, isApiFailure } from "@/apihelpers"
import MapEditor from "@/components/maps/MapEditor.vue"
import MapGrid from "@/components/maps/MapGrid.vue"
import MapViewer from "@/components/maps/MapViewer.vue"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import { useConfirmation } from "@/composables/useConfirmation"
import { useCampaignStore } from "@/stores/campaignStore"
import { mapCategories, type CampaignMap, type MapTarget } from "@/types/maps"
import { resourceLabels } from "@/types/tagTypes"
import { withExpectedRevision } from "@/utils/concurrency"
import { resourceRoute } from "@/utils/resourceLinks"

const route = useRoute()
const router = useRouter()
const { selectedCampaignId: campaign } = useCampaignStore()
const { canWriteSharedResources } = useCampaignAuthorization()
const confirmAction = useConfirmation()
const endpoint = computed(() => `campaigns/${campaign.value}/maps`)
const maps = ref<CampaignMap[]>([])
const selected = computed(() => maps.value.find(map => map.id === Number(route.params.mapId)))
const editing = ref(false)
const removing = ref(false)
const loading = ref(true)
const error = ref("")
const category = ref("")
const filtered = computed(() => maps.value.filter(item => !category.value || category.value === item.category))
let generation = 0

async function load() {
  const request = ++generation
  editing.value = false
  loading.value = true
  error.value = category.value = ""
  maps.value = []
  const result = await GetAPI<CampaignMap[]>(endpoint.value)
  if (request !== generation) return
  loading.value = false
  if (isApiFailure(result)) error.value = "Maps could not be loaded."
  else maps.value = result
}
watch(campaign, load, { immediate: true })
watch(() => route.params.mapId, () => { editing.value = false })

function linkRoute(target: MapTarget) {
  if (target.character) return {
    name: "CharacterOverview", params: { personId: target.id }, query: { campaign: campaign.value },
  }
  return resourceRoute(campaign.value!, target.kind, target.id, null)
}

async function saved(item: CampaignMap) {
  maps.value = [item, ...maps.value.filter(other => other.id !== item.id)]
    .sort((a, b) => a.name.localeCompare(b.name))
  category.value = error.value = ""
  editing.value = false
  await nextTick()
  await router.push({ name: "Maps", params: { mapId: item.id }, query: { campaign: campaign.value } })
}

async function remove(item: CampaignMap) {
  if (!await confirmAction("Delete map?", "Delete map",
    `Delete “${item.name}” and its image? Linked entries will be kept.`)) return
  if (selected.value !== item) return
  removing.value = true
  const response = await DeleteAPI(withExpectedRevision(endpoint.value + "/" + item.id, item.revision))
  removing.value = false
  if (isApiFailure(response)) {
    if (selected.value === item) error.value = response.message
    return
  }
  if (!maps.value.includes(item)) return
  const viewingDeletedMap = selected.value === item
  maps.value = maps.value.filter(other => other.id !== item.id)
  if (!viewingDeletedMap) return
  category.value = ""
  await router.replace({ name: "Maps", params: { mapId: "" }, query: { campaign: campaign.value } })
}
</script>

<template>
  <section v-if="campaign" class="resource-view maps">
    <header class="view-header actions">
      <h2>{{ selected?.name || "Maps" }}</h2>
      <RouterLink v-if="route.params.mapId" class="button-link"
        :to="{ name: 'Maps', params: { mapId: '' }, query: { campaign } }">All maps</RouterLink>
      <template v-if="canWriteSharedResources && !loading && !error">
        <button v-if="!route.params.mapId" type="button" @click="editing = true">Add map</button>
        <template v-else-if="selected">
          <button type="button" :disabled="removing" @click="editing = true">Edit map</button>
          <button type="button" class="danger" :disabled="removing" @click="remove(selected)">Delete map</button>
        </template>
      </template>
    </header>
    <p v-if="loading" role="status">Loading maps…</p>
    <p v-else-if="error" role="alert" class="form-error">
      {{ error }} <button type="button" @click="load">Reload maps</button>
    </p>
    <article v-else-if="selected" class="resource-detail-panel">
      <p class="resource-detail-kicker">{{ selected.category }} · Map</p>
      <MapViewer :key="selected.id + '-' + selected.revision" :name="selected.name"
        :src="`${apiUrl}${endpoint}/${selected.id}/image?v=${selected.revision}`" />
      <p class="hint">Drag to move. Scroll or pinch to zoom. Use the arrow keys to pan and 0 to reset.</p>
      <p v-if="selected.description" class="resource-description">{{ selected.description }}</p>
      <div v-if="selected.tags.length" class="actions">
        <RouterLink v-for="tag in selected.tags" :key="tag" class="button-link"
          :to="{ name: 'Search', query: { campaign, q: tag } }">{{ tag }}</RouterLink>
      </div>
      <h3 v-if="selected.links.length">Linked entries</h3>
      <div class="actions">
        <RouterLink v-for="target in selected.links" :key="target.kind + target.id" class="button-link"
          :to="linkRoute(target)">{{ target.character ? "Character" : resourceLabels[target.kind] }} · {{ target.label }}</RouterLink>
      </div>
    </article>
    <p v-else-if="route.params.mapId" class="empty-text">This map is unavailable in this campaign.</p>
    <article v-else class="resource-detail-panel">
      <p v-if="!maps.length" class="empty-text">
        No maps yet. <template v-if="canWriteSharedResources">Add a map or promote an existing attachment from Images.</template>
      </p>
      <template v-else>
        <label>Filter maps
          <select v-model="category">
            <option value="">All categories</option>
            <option v-for="option in mapCategories" :key="option">{{ option }}</option>
          </select>
        </label>
        <MapGrid v-if="filtered.length" :campaign="campaign" :maps="filtered" />
        <p v-else class="empty-text">No maps in this category.</p>
      </template>
    </article>
    <MapEditor v-if="editing" :campaign="campaign" :item="selected" @close="editing = false" @saved="saved" />
  </section>
</template>

<style scoped>
.maps { min-width: 0; overflow-wrap: anywhere; }
.actions { display: flex; flex-wrap: wrap; align-items: center; gap: .65rem; }
.actions h2 { margin-right: auto; white-space: normal; }
.actions .button-link { white-space: normal; max-width: 100%; }
label { max-width: 16rem; margin-bottom: 1rem; }
.hint { font-size: .9rem; color: var(--color-text-muted); }
</style>
