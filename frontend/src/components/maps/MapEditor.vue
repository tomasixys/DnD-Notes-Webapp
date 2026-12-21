<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue"
import { apiUrl, GetAPI, isApiFailure, PostFormDataAPI, PutFormDataAPI } from "@/apihelpers"
import Popup from "@/components/Popup.vue"
import TagInput from "@/components/TagInput.vue"
import { useDraftGuard } from "@/composables/useDraftGuard"
import { useResourceEditor } from "@/composables/useResourceEditor"
import type { GalleryEntry } from "@/types/gallery"
import { mapCategories, type CampaignMap, type MapTarget } from "@/types/maps"
import { resourceLabels } from "@/types/tagTypes"
import { withExpectedRevision } from "@/utils/concurrency"

const props = defineProps<{ campaign: number, item?: CampaignMap, source?: GalleryEntry }>()
const emit = defineEmits<{ close: [], saved: [item: CampaignMap] }>()
const endpoint = `campaigns/${props.campaign}/maps`
const title = props.item ? "Edit map" : props.source ? "Promote to map" : "Add map"
const form = reactive({
  name: props.item?.name ?? props.source?.caption ?? "",
  category: props.item?.category ?? "Other",
  description: props.item?.description ?? "",
  tags: props.item?.tags.join(", ") ?? "",
  links: [...(props.item?.links ?? [])],
})
const targets = ref<MapTarget[]>([])
const loading = ref(true)
const loadFailed = ref(false)
const query = ref("")
const busy = ref(false)
const error = ref("")
const file = ref<File>()
const preview = ref("")
const original = props.source ? apiUrl + props.source.url
  : props.item ? apiUrl + endpoint + "/" + props.item.id + "/image" : ""
const { canDiscard } = useDraftGuard(() => true, () => form, {
  hasFile: () => !!file.value, saving: () => busy.value,
})
useResourceEditor(() => [{
  campaignId: props.campaign, resourceType: "map", resourceId: props.item?.id ?? null,
  revision: props.item?.revision,
}])

function key(target: MapTarget) {
  return target.kind + "-" + target.id
}

function label(target: MapTarget) {
  return (target.character ? "Character" : resourceLabels[target.kind]) + " · " + target.label
}

const available = computed(() => {
  const selected = new Set(form.links.map(key))
  return targets.value.filter(target =>
    !selected.has(key(target)) && label(target).toLowerCase().includes(query.value.trim().toLowerCase()),
  )
})

async function loadTargets() {
  loading.value = true
  const result = await GetAPI<MapTarget[]>(endpoint + "/targets")
  loadFailed.value = isApiFailure(result)
  if (!isApiFailure(result)) targets.value = result.filter(target =>
    target.kind !== props.source?.parentType || target.id !== props.source?.parentId,
  )
  loading.value = false
}
onMounted(loadTargets)
onBeforeUnmount(() => { if (preview.value) URL.revokeObjectURL(preview.value) })

function choose(event: Event) {
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = ""
  error.value = ""
  const input = event.target as HTMLInputElement
  file.value = input.files?.[0]
  if (!file.value) return
  if (file.value.size > 10 * 1024 * 1024) {
    error.value = "Choose an image up to 10 MB."
    file.value = undefined
    input.value = ""
    return
  }
  preview.value = URL.createObjectURL(file.value)
}

async function save() {
  if (busy.value || !form.name.trim()) return
  busy.value = true
  error.value = ""
  const data = new FormData()
  data.append("details", JSON.stringify({
    ...form, tags: form.tags.split(","), links: form.links.map(({ kind, id }) => ({ kind, id })),
  }))
  if (file.value) data.append("image", file.value)
  if (props.source) data.append("gallery_id", props.source.url.split("/").pop()!)
  const response = props.item
    ? await PutFormDataAPI<CampaignMap>(withExpectedRevision(endpoint + "/" + props.item.id, props.item.revision), data)
    : await PostFormDataAPI<CampaignMap>(endpoint, data)
  busy.value = false
  if (isApiFailure(response)) error.value = response.message
  else emit("saved", response)
}

function close() {
  if (canDiscard()) emit("close")
}
</script>

<template>
  <Popup :title="title" @close="close">
    <form class="resource-form" @submit.prevent="save">
      <p class="sharing-notice">Everyone in the campaign can see this map. Campaign editors can change it.</p>
      <p v-if="source">This moves the image out of Images and keeps it linked to {{ source.source }}.</p>
      <fieldset :disabled="busy">
        <label>Map name <input v-model="form.name" maxlength="255" required autofocus /></label>
        <label>Category
          <select v-model="form.category">
            <option v-for="category in mapCategories" :key="category">{{ category }}</option>
          </select>
        </label>
        <label v-if="!source">{{ item ? "Replace map image (optional)" : "Map image" }}
          <input type="file" accept="image/jpeg,image/png,image/webp,image/gif" :required="!item" @change="choose" />
          <small>JPEG, PNG, WebP or GIF up to 10 MB</small>
        </label>
        <img v-if="preview || original" :src="preview || original" alt="Map preview" />
        <label>Description <textarea v-model="form.description" rows="3" /></label>
        <TagInput v-model="form.tags" label="Tags" labels-only />
        <div>
          <label>Linked entries
            <input v-model="query" type="search" placeholder="Find a session, person, location or faction" />
          </label>
          <p v-if="loading" role="status">Loading entries…</p>
          <p v-else-if="loadFailed" role="alert">
            Could not load entries. <button type="button" @click="loadTargets">Retry</button>
          </p>
          <div v-else class="choices">
            <button v-for="target in available" :key="key(target)" type="button" class="secondary"
              @click="form.links.push(target); query = ''">+ {{ label(target) }} · #{{ target.id }}</button>
            <small v-if="!available.length">No more matching entries.</small>
          </div>
          <div v-if="form.links.length" class="chosen">
            <button v-for="(target, index) in form.links" :key="key(target)" type="button" class="secondary"
              :aria-label="'Unlink ' + label(target)" @click="form.links.splice(index, 1)">
              {{ label(target) }} · #{{ target.id }} ×
            </button>
          </div>
        </div>
      </fieldset>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="resource-form-actions">
        <button type="button" class="secondary" :disabled="busy" @click="close">Cancel</button>
        <button type="submit" :disabled="busy || !form.name.trim() || (!file && !item && !source)">
          {{ busy ? "Saving…" : source ? "Promote to map" : "Save map" }}
        </button>
      </div>
    </form>
  </Popup>
</template>

<style scoped>
fieldset { display: grid; gap: .8rem; padding: 0; border: 0; margin: 0; }
fieldset, input, label, select, textarea { min-width: 0; max-width: 100%; }
img { max-height: 10rem; max-width: 100%; margin: auto; }
textarea { min-height: 5rem; }
.choices, .chosen { display: flex; flex-wrap: wrap; gap: .35rem; margin-block: .5rem; }
.choices { max-height: 9rem; overflow-y: auto; }
.choices button, .chosen button { padding: .55rem; text-align: left; overflow-wrap: anywhere; white-space: normal; }
.chosen button { border-color: var(--color-accent); }
</style>
