import { announce } from "@/composables/useOperation"
import { useRecentEntries } from "@/stores/recentEntries"
import { useConfirmation } from "@/composables/useConfirmation"
import { computed, ref, shallowRef, watch } from "vue"

import { DeleteAPI, GetAPI, isApiFailure, PostAPI, PutAPI } from "@/apihelpers"
import { useDraftGuard } from "@/composables/useDraftGuard"
import { useResourceEditor } from "@/composables/useResourceEditor"
import { useRouteEntrySelection } from "@/composables/useRouteEntrySelection"
import { useCampaignStore } from "@/stores/campaignStore"
import type { DeleteResponseDto } from "@/types/DataTransferObjects"
import { ViewModes } from "@/types/viewTypes"
import { withExpectedRevision } from "@/utils/concurrency"
import { compareByName, removeById, upsertById } from "@/utils/resourceCollections"

type Entry = { id: number, name: string, revision: number, campaignId: number }

export function useNamedResources<T extends Entry>(options: {
  routeName: "People" | "Locations" | "Factions"
  resourceType: "person" | "location" | "faction"
  form: object
  payload: () => { name: string }
  deletionWarning: (entry: T) => string
  afterDelete?: (entry: T) => void
}) {
  const confirmAction = useConfirmation()
  const { selectedCampaignId } = useCampaignStore()
  const entries = shallowRef<T[]>([])
  const viewMode = ref(ViewModes.Details)
  const loading = ref(false)
  const saving = ref(false)
  const loadFailed = ref(false)
  const error = ref("")
  const endpoint = computed(() =>
    `campaigns/${selectedCampaignId.value}/${options.routeName.toLowerCase()}`,
  )
  const { selectedEntry, entryIdFromUrl, openEntry, ensureDefaultEntry, replaceWithFirstEntry } =
    useRouteEntrySelection({
      entries,
      routeName: options.routeName,
      onRouteEntryChange: closeForm,
    })

  const recent = useRecentEntries()
  recent.track(options.routeName, () => selectedEntry.value && ({ id: selectedEntry.value.id, title: selectedEntry.value.name }))

  const editing = () => viewMode.value !== ViewModes.Details
  const { canDiscard } = useDraftGuard(editing, () => options.form, {
    saving: () => saving.value,
  })
  const target = shallowRef<T | null>(null)
  watch(viewMode, mode => {
    target.value = mode === ViewModes.Edit ? selectedEntry.value : null
    error.value = ""
  }, { flush: "sync" })
  useResourceEditor(() => selectedCampaignId.value && (editing() || saving.value) ? [{
    campaignId: selectedCampaignId.value,
    resourceType: options.resourceType,
    resourceId: target.value?.id ?? null,
    revision: target.value?.revision,
  }] : [])

  function closeForm() {
    viewMode.value = ViewModes.Details
    error.value = ""
  }

  let generation = 0
  async function load() {
    const request = ++generation
    loading.value = true
    loadFailed.value = false
    if (!selectedCampaignId.value) return
    const result = await GetAPI<T[]>(endpoint.value)
    if (request !== generation) return
    loading.value = false
    if (!Array.isArray(result)) {
      loadFailed.value = true
      return
    }
    entries.value = result
    await ensureDefaultEntry()
  }
  watch(selectedCampaignId, () => {
    closeForm()
    entries.value = []
    void load()
  }, { immediate: true })

  async function save() {
    if (!editing() || saving.value || !selectedCampaignId.value) return
    const current = target.value
    if (viewMode.value === ViewModes.Edit && (!current
      || current.id !== selectedEntry.value?.id
      || current.campaignId !== selectedCampaignId.value)) return
    const payload = options.payload()
    if (!payload.name) {
      error.value = "Enter a name."
      return
    }
    const base = endpoint.value
    saving.value = true
    error.value = ""
    try {
      const result = current
        ? await PutAPI<T>(withExpectedRevision(`${base}/${current.id}`, current.revision), payload)
        : await PostAPI<T>(base, payload)
      if (base !== endpoint.value) return
      if (isApiFailure(result)) {
        error.value = result.message
        return
      }
      announce("Changes saved.")
      entries.value = upsertById(entries.value, result, compareByName)
      closeForm()
      saving.value = false
      await openEntry(result.id)
    } finally {
      saving.value = false
    }
  }

  async function remove() {
    const current = selectedEntry.value
    if (!current || saving.value || current.campaignId !== selectedCampaignId.value) return
    if (!await confirmAction("Delete entry?", "Delete entry", options.deletionWarning(current))) return
    const base = endpoint.value
    saving.value = true
    try {
      const result = await DeleteAPI<DeleteResponseDto>(
        withExpectedRevision(`${base}/${current.id}`, current.revision),
      )
      if (base !== endpoint.value) return
      if (isApiFailure(result)) {
        error.value = result.message
        return
      }
      announce("Entry deleted.")
      recent.forget(options.routeName, current.id)
      entries.value = removeById(entries.value, result.deletedId)
      options.afterDelete?.(current)
      saving.value = false
      await replaceWithFirstEntry()
    } finally {
      saving.value = false
    }
  }

  return {
    entries, selectedEntry, entryIdFromUrl, viewMode, openEntry,
    load, loading, loadFailed, error, saving, save, remove, canDiscard,
  }
}
