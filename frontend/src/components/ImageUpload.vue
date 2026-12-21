<script setup lang="ts">
import { onBeforeUnmount, ref } from "vue"
import Popup from "@/components/Popup.vue"
import { isApiFailure, PostFormDataAPI } from "@/apihelpers"
import type { GalleryRead } from "@/types/gallery"

const props = defineProps<{ endpoint: string }>()
const emit = defineEmits<{ close: [], saved: [gallery: GalleryRead] }>()
const image = ref<File>()
const preview = ref("")
const caption = ref("")
const error = ref("")
const busy = ref(false)

function clearPreview() {
  if (preview.value) URL.revokeObjectURL(preview.value)
  preview.value = ""
}
onBeforeUnmount(clearPreview)

function choose(event: Event) {
  clearPreview()
  image.value = undefined
  error.value = ""
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  if (file.size > 10 * 1024 * 1024) {
    error.value = "Choose an image up to 10 MB."
    return
  }
  image.value = file
  preview.value = URL.createObjectURL(file)
}

async function upload() {
  if (!image.value || busy.value) return
  const data = new FormData()
  data.append("image", image.value)
  data.append("caption", caption.value.trim())
  busy.value = true
  error.value = ""
  const result = await PostFormDataAPI<GalleryRead>(props.endpoint, data)
  busy.value = false
  if (isApiFailure(result)) error.value = result.message
  else emit("saved", result)
}
</script>

<template>
  <Popup title="Add image" @close="!busy && emit('close')">
    <form class="resource-form" @submit.prevent="upload">
      <p class="sharing-notice">Everyone in this campaign can see this image and its caption.</p>
      <label>Image file
        <input type="file" accept="image/jpeg,image/png,image/webp,image/gif" required
          :disabled="busy" @change="choose" />
      </label>
      <small>JPEG, PNG, WebP or GIF up to 10 MB</small>
      <img v-if="preview" :src="preview" alt="Upload preview"
        @error="error = 'Choose a readable image file.'; image = undefined" />
      <label>Caption
        <input v-model="caption" maxlength="180" placeholder="Defaults to the file name" :disabled="busy" />
      </label>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>
      <div class="resource-form-actions">
        <button type="button" class="secondary" :disabled="busy" @click="emit('close')">Cancel</button>
        <button type="submit" :disabled="busy || !image">{{ busy ? "Uploading…" : "Upload image" }}</button>
      </div>
    </form>
  </Popup>
</template>

<style scoped>
img { max-width: 100%; max-height: 32dvh; margin: auto; }
label, input { min-width: 0; max-width: 100%; }
</style>
