import { computed, ref, watch } from "vue"
import { onBeforeRouteLeave, onBeforeRouteUpdate } from "vue-router"

// Snapshot the populated form when editing starts. File inputs are tracked
// separately because File objects do not serialize their contents.
export function useDraftGuard(
  active: () => boolean,
  fields: () => unknown,
  options: {
    hasFile?: () => boolean
    saving?: () => boolean
    message?: string
  } = {},
) {
  const initial = ref("")
  watch(active, editing => {
    initial.value = editing ? JSON.stringify(fields()) : ""
  }, { immediate: true, flush: "sync" })

  const dirty = computed(() => active() && (
    options.hasFile?.() || JSON.stringify(fields()) !== initial.value
  ))

  function canDiscard() {
    if (options.saving?.()) return false
    return !dirty.value || window.confirm(options.message ?? "Discard unsaved changes?")
  }

  onBeforeRouteUpdate((to, from) => (to.path === from.path && to.query.campaign === from.query.campaign) || canDiscard())
  onBeforeRouteLeave(to => to.meta.authPage === true || canDiscard())
  watch(dirty, (unsaved, _, onCleanup) => {
    if (!unsaved) return
    function warnOnClose(event: BeforeUnloadEvent) {
      event.preventDefault()
      event.returnValue = true
    }
    window.addEventListener("beforeunload", warnOnClose)
    onCleanup(() => window.removeEventListener("beforeunload", warnOnClose))
  })
  return { canDiscard }
}
