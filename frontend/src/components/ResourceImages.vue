<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue"
import { RouterLink, useRouter } from "vue-router"
import { apiUrl, DeleteAPI, GetAPI, isApiFailure } from "@/apihelpers"
import MapEditor from "@/components/maps/MapEditor.vue"
import MapGrid from "@/components/maps/MapGrid.vue"
import type { CampaignMap } from "@/types/maps"
import ImageUpload from "@/components/ImageUpload.vue"
import ImageViewer from "@/components/ImageViewer.vue"
import { useConfirmation } from "@/composables/useConfirmation"
import { useResourceEditor } from "@/composables/useResourceEditor"
import { useCampaignStore } from "@/stores/campaignStore"
import type { GalleryEntry, GalleryRead, ImageParent } from "@/types/gallery"
import { resourceLabels } from "@/types/tagTypes"
import { resourceRoute } from "@/utils/resourceLinks"

const props = defineProps<{ type?: ImageParent, id?: number, large?: boolean }>()
const { selectedCampaignId } = useCampaignStore()
const router = useRouter()
const promoting = ref<GalleryEntry>()
const confirmAction = useConfirmation()
const endpoint = computed(() => {
  const base = `campaigns/${selectedCampaignId.value}/gallery`
  return props.type ? `${base}/${props.type}/${props.id}` : base
})
const gallery = ref<GalleryRead>()
const adding = ref(false)
const deleting = ref(false)
const error = ref("")
const notice = ref("")
const selected = ref<GalleryEntry>()
const filter = ref("")
const visible = computed(() => (gallery.value?.images ?? []).filter(entry =>
  !filter.value || category(entry) === filter.value,
))
const categories = computed(() => [...new Set(gallery.value?.images.map(category))])
let generation = 0

function category(entry: GalleryEntry) {
  if (entry.character) return "Character"
  return entry.parentType ? resourceLabels[entry.parentType] : "Campaign"
}

function sourceRoute(entry: GalleryEntry) {
  const campaign = selectedCampaignId.value!
  if (entry.character) return { name: "CharacterImages", params: { personId: entry.parentId }, query: { campaign } }
  if (!entry.parentType || !entry.parentId) return { name: "Dashboard", query: { campaign } }
  return resourceRoute(campaign, entry.parentType, entry.parentId, null)
}

async function load() {
  const request = ++generation
  gallery.value = undefined
  adding.value = deleting.value = false
  selected.value = promoting.value = undefined
  filter.value = error.value = notice.value = ""
  if (!selectedCampaignId.value) return
  const response = await GetAPI<GalleryRead>(endpoint.value, { notifyFailures: false })
  if (request !== generation) return
  if (isApiFailure(response)) error.value = "Images could not be loaded."
  else gallery.value = response
}
watch(endpoint, load, { immediate: true })
useResourceEditor(() => selectedCampaignId.value && (adding.value || deleting.value) ? [{
  campaignId: selectedCampaignId.value, resourceType: "gallery", resourceId: null,
}] : [])

async function promoted(item: CampaignMap) {
  promoting.value = undefined
  await nextTick()
  await router.push({ name: "Maps", params: { mapId: item.id }, query: { campaign: selectedCampaignId.value } })
}

function uploaded(result: GalleryRead) {
  gallery.value = result
  adding.value = false
  notice.value = "Image added."
}

function step(delta: number) {
  const list = visible.value
  if (!selected.value || !list.length) return
  selected.value = list[(list.indexOf(selected.value) + delta + list.length) % list.length]
}

async function remove(entry: GalleryEntry) {
  const request = generation
  if (!await confirmAction("Delete image?", "Delete image",
    `Delete “${entry.caption}” from ${entry.source} and the campaign gallery?`)) return
  if (request !== generation) return
  deleting.value = true
  error.value = notice.value = ""
  const response = await DeleteAPI(entry.url)
  if (request !== generation) return
  deleting.value = false
  if (isApiFailure(response)) {
    error.value = response.message
    return
  }
  selected.value = undefined
  if (gallery.value) gallery.value.images = gallery.value.images.filter(item => item.url !== entry.url)
  if (!visible.value.length) filter.value = ""
  notice.value = "Image deleted."
}
</script>

<template>
  <section class="images">
    <header class="image-actions">
      <h4 v-if="type && !large">Images</h4>
      <span v-if="gallery" class="image-count">{{ visible.length }} {{ visible.length === 1 ? "image" : "images" }}</span>
      <select v-if="!type && categories.length > 1" v-model="filter" aria-label="Filter images by source">
        <option value="">All sources</option>
        <option v-for="label in categories" :key="label">{{ label }}</option>
      </select>
      <button v-if="gallery?.canUpload" type="button" class="secondary" @click="adding = true">Add image</button>
    </header>
    <p v-if="error && !selected" role="alert" class="form-error">
      {{ error }} <button type="button" @click="load">Retry</button>
    </p>
    <p v-else-if="!gallery" role="status">Loading images…</p>
    <p v-else-if="!gallery.images.length" class="empty-text">
      {{ type ? "No images yet." : "Add images to a session, person, character, location or faction to see them here." }}
    </p>
    <p v-if="notice" class="form-success" role="status">{{ notice }}</p>
    <div class="image-grid" :class="{ large }">
      <button v-for="entry in visible" :key="entry.url" type="button" class="image-card"
        @click="selected = entry; error = ''">
        <img :src="apiUrl + entry.url + (large ? '' : '?thumbnail=true')"
          :alt="entry.caption" loading="lazy" decoding="async" />
        <span v-if="!type" class="source">{{ category(entry) }} · {{ entry.source }}</span>
        <strong aria-hidden="true">{{ entry.caption }}</strong>
      </button>
    </div>
    <template v-if="selectedCampaignId && gallery?.maps?.length">
      <h4>Maps</h4>
      <MapGrid :campaign="selectedCampaignId" :maps="gallery.maps" />
    </template>
    <MapEditor v-if="promoting && selectedCampaignId" :source="promoting" :campaign="selectedCampaignId"
      @close="promoting = undefined" @saved="promoted" />
    <ImageUpload v-if="adding" :endpoint="endpoint" @close="adding = false" @saved="uploaded" />
    <ImageViewer v-if="selected" :title="selected.caption" :src="apiUrl + selected.url"
      :navigable="visible.length > 1 && !deleting" @step="step" @close="!deleting && (selected = undefined)">
      <div class="image-actions">
        <RouterLink v-if="!type" class="button-link" :to="sourceRoute(selected)">
          {{ category(selected) }} · {{ selected.source }}
        </RouterLink>
        <button v-if="selected.canDelete" type="button" class="secondary" :disabled="deleting"
          @click="promoting = selected; selected = undefined">Promote to map</button>
        <button v-if="selected.canDelete" type="button" class="danger" :disabled="deleting"
          @click="remove(selected)">Delete image</button>
      </div>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
    </ImageViewer>
  </section>
</template>

<style scoped>
.images { min-width: 0; margin-block: 1.25rem; }
.image-actions { display: flex; align-items: center; flex-wrap: wrap; gap: .75rem; margin-block: 1rem; }
.image-actions h4 { margin: 0; }
.image-actions select { width: auto; }
.image-actions .button-link { max-width: 100%; white-space: normal; overflow-wrap: anywhere; }
.image-count, .source { font-size: .9rem; color: var(--color-text-muted); }
.image-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, clamp(8rem, 18vw, 13rem)), 1fr));
  gap: .9rem;
}
.image-card {
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  align-items: stretch;
  gap: .45rem;
  text-align: left;
  padding: .5rem;
  min-width: 0;
  background: var(--color-bg-soft);
  color: var(--color-text);
  border: 1px solid var(--color-border);
  border-radius: .8rem;
  white-space: normal;
  overflow-wrap: anywhere;
  cursor: zoom-in;
}
.image-card:hover, .image-card:focus-visible { border-color: var(--color-accent); }
.image-card img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; border-radius: .5rem; }
.image-card strong { font-weight: 600; }
.large { grid-template-columns: minmax(0, 1fr); gap: 1.5rem; }
.large img { aspect-ratio: auto; max-height: 78dvh; object-fit: contain; }
</style>
