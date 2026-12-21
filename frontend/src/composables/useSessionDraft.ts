import { computed, ref, watch, type ComputedRef } from "vue"
import { onBeforeRouteLeave, onBeforeRouteUpdate } from "vue-router"

import { useResourceEditor } from "@/composables/useResourceEditor"
import { useCampaignStore } from "@/stores/campaignStore"
import type { SessionListItemDto } from "@/types/DataTransferObjects"

type SessionForm = {
  date: string
  title: string
  description: string
  tags: string
}

type SessionDraft = {
  readonly campaignId: number
  readonly target: Readonly<Pick<SessionListItemDto, "id" | "revision">> | null
  readonly initial: Readonly<SessionForm>
  form: SessionForm
  saving: boolean
  error: string
}

function currentLocalDate() {
  const today = new Date()
  const year = today.getFullYear()
  const month = String(today.getMonth() + 1).padStart(2, "0")
  const day = String(today.getDate()).padStart(2, "0")
  return `${year}-${month}-${day}`
}

// The parent route owns the draft so switching between Notes and Rolls is safe.
export function useSessionDraft(selectedSessionId: ComputedRef<number | null>) {
  const { selectedCampaignId } = useCampaignStore()
  const draft = ref<SessionDraft | null>(null)

  function beginDraft(session?: SessionListItemDto) {
    const campaignId = selectedCampaignId.value
    if (!campaignId || (session && session.campaignId !== campaignId)) return
    const initial = {
      date: session?.date ?? currentLocalDate(),
      title: session?.title ?? "",
      description: session?.description ?? "",
      tags: session?.tags.map(tag => tag.value).join(", ") ?? "",
    }
    draft.value = {
      campaignId,
      target: session ? { id: session.id, revision: session.revision } : null,
      initial,
      form: { ...initial },
      saving: false,
      error: "",
    }
  }

  const dirty = computed(() => {
    if (!draft.value) return false
    const { initial, form } = draft.value
    return (Object.keys(initial) as (keyof SessionForm)[]).some(key => initial[key] !== form[key])
  })
  function canDiscard() {
    if (draft.value?.saving) return false
    return !dirty.value || window.confirm("Discard unsaved session notes?")
  }
  onBeforeRouteUpdate((to, from) => (to.params.id === from.params.id && to.query.campaign === from.query.campaign) || canDiscard())
  onBeforeRouteLeave(to => to.meta.authPage === true || canDiscard())

  // Only discard after navigation succeeds, including browser Back and Forward.
  watch([selectedCampaignId, selectedSessionId], () => { draft.value = null })
  watch(dirty, (unsaved, _, onCleanup) => {
    if (!unsaved) return
    function warnOnClose(event: BeforeUnloadEvent) {
      event.preventDefault()
      event.returnValue = true
    }
    window.addEventListener("beforeunload", warnOnClose)
    onCleanup(() => window.removeEventListener("beforeunload", warnOnClose))
  })

  useResourceEditor(() => {
    const current = draft.value
    if (!current) return []
    return [{
      campaignId: current.campaignId,
      resourceType: "session",
      resourceId: current.target?.id ?? null,
      revision: current.target?.revision,
      getDraftText: () => {
        const { date, title, description, tags } = current.form
        return [date, title, description, tags].filter(Boolean).join("\n\n")
      },
    }]
  })

  return { draft, beginDraft }
}
