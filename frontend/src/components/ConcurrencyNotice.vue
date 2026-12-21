<script setup lang="ts">
import { ref } from "vue"
import { useConcurrencyStore } from "@/stores/concurrencyStore"

defineProps<{ refreshFailed: boolean }>()
const emit = defineEmits<{ refresh: [] }>()
const concurrency = useConcurrencyStore()
const draftCopyStatus = ref("")

function visibleDraftText() {
  const controls = document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>(
    "#app-content input:not([type='password']):not([type='file']), "
    + "#app-content textarea, #app-content select",
  )
  return Array.from(controls)
    .map((control) => {
      const label = (
        control.getAttribute("aria-label")
        || control.getAttribute("name")
        || control.id
        || control.closest("label")?.textContent?.trim()
        || "Field"
      )
      const value = control instanceof HTMLInputElement && control.type === "checkbox"
        ? (control.checked ? "yes" : "no")
        : control.value
      return `${label}: ${value}`
    })
    .filter((line) => line.split(": ", 2)[1]?.trim())
    .join("\n\n")
}

async function copyDraft() {
  const draft = concurrency.getDraftText() ?? visibleDraftText()
  if (!draft) {
    draftCopyStatus.value = "No open form values found."
    return
  }
  try {
    await navigator.clipboard.writeText(draft)
    draftCopyStatus.value = "Draft copied."
  } catch {
    draftCopyStatus.value = "Copy was blocked by the browser."
  }
}
</script>

<template>
  <aside
    class="concurrency-notice"
    aria-live="polite"
  >
    <div>
      <strong>
        {{ concurrency.conflict.value
          ? "Your changes were not saved."
          : concurrency.accessChanged.value
            ? "Your campaign access changed."
            : "The resource you are editing changed in another client." }}
      </strong>
      <p v-if="concurrency.conflict.value">
        Copy any draft text you want to keep, then refresh this view and
        reapply it to the current version.
      </p>
      <p v-else-if="concurrency.accessChanged.value">
        Refresh to update your campaign list and current permissions. Any
        open form values remain untouched until you choose to refresh.
      </p>
      <p v-else>
        Your draft is preserved. Copy it before refreshing to load the
        updated resource, then reapply your changes.
      </p>
    </div>
    <div class="concurrency-notice-actions">
      <button
        v-if="concurrency.conflict.value || concurrency.remoteChanges.value.length"
        type="button"
        class="secondary"
        @click="copyDraft"
      >
        Copy draft
      </button>
      <button type="button" @click="emit('refresh')">
        Refresh view
      </button>
      <button
        type="button"
        class="secondary"
        @click="concurrency.dismissNotice"
      >
        Keep working
      </button>
    </div>
    <span v-if="refreshFailed" role="alert">
      Refresh failed. Your draft is still open.
    </span>
    <span v-if="draftCopyStatus" class="sr-only" aria-live="polite">
      {{ draftCopyStatus }}
    </span>
  </aside>
</template>
