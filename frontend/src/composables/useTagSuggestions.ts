import { inject, provide, ref, shallowRef, watch, type InjectionKey } from "vue"
import { GetAPI } from "@/apihelpers"
import { useCampaignStore } from "@/stores/campaignStore"
import type { TagSuggestion } from "@/types/tagTypes"

const key: InjectionKey<ReturnType<typeof createSuggestions>> = Symbol("tag suggestions")

// All fields in an editor share a single lazy request. Drop the catalogue
// when the form closes so newly created entries appear on the next edit.
function createSuggestions() {
  const { selectedCampaignId } = useCampaignStore()
  const entries = shallowRef<TagSuggestion[] | null>(null)
  const loading = ref(false)
  const failed = ref(false)
  let generation = 0

  function reset() {
    generation++
    entries.value = null
    failed.value = false
    loading.value = false
  }

  async function load() {
    const id = selectedCampaignId.value
    if (!id || loading.value || entries.value) return
    const request = ++generation
    loading.value = true
    failed.value = false
    const result = await GetAPI<TagSuggestion[]>(`campaigns/${id}/tags/suggestions`)
    if (request !== generation) return
    loading.value = false
    if (Array.isArray(result)) entries.value = result
    else failed.value = true
  }

  watch(selectedCampaignId, reset)
  return { entries, loading, failed, load, reset }
}

export function provideTagSuggestions(editing: () => boolean) {
  const suggestions = createSuggestions()
  provide(key, suggestions)
  watch(editing, suggestions.reset)
}

export function useTagSuggestions() {
  return inject(key) ?? createSuggestions()
}
