import { onBeforeUnmount, onMounted, ref, watch } from "vue"
import { useRoute, useRouter } from "vue-router"

import { GetAPI, isApiFailure } from "@/apihelpers"
import { useAccountNotificationStore } from "@/stores/accountNotificationStore"
import { useAuthStore } from "@/stores/authStore"
import { useCampaignStore } from "@/stores/campaignStore"
import { useConcurrencyStore } from "@/stores/concurrencyStore"
import { useSearchStore } from "@/stores/searchStore"
import type { CampaignsDto } from "@/types/DataTransferObjects"

export function useAppRefresh() {
  const route = useRoute()
  const router = useRouter()
  const auth = useAuthStore()
  const notifications = useAccountNotificationStore()
  const { selectedCampaignId, setCampaigns } = useCampaignStore()
  const concurrency = useConcurrencyStore()
  const refreshFailed = ref(false)
  let timer: number | undefined

  function canPoll() {
    return auth.isAuthenticated.value && !route.meta.authPage && !route.meta.accountPage
  }

  async function refresh(quiet: boolean) {
    const campaignId = selectedCampaignId.value
    const userId = auth.user.value?.id
    const path = route.fullPath
    if (!canPoll() || (quiet && concurrency.hasActiveEditors.value)) return
    const response = await GetAPI<CampaignsDto[]>("campaigns")
    // A response from a previous view must never remount the current editor.
    if (!canPoll() || path !== route.fullPath || userId !== auth.user.value?.id
      || campaignId !== selectedCampaignId.value) return
    if (isApiFailure(response) || !Array.isArray(response)) {
      if (!quiet) refreshFailed.value = true
      return
    }
    if (concurrency.hasActiveEditors.value) {
      if (quiet || !window.confirm("Discard open drafts and refresh this view?")) return
    }
    refreshFailed.value = false
    setCampaigns(response)
    useSearchStore().clearSearchCache()
    if (campaignId !== selectedCampaignId.value) {
      await router.replace({ name: "Dashboard" })
      return
    }
    concurrency.refreshCurrentView(campaignId)
  }

  async function pollCampaignChanges() {
    const id = selectedCampaignId.value
    if (!canPoll() || id === null) return
    const changed = await concurrency.pollCampaignChanges(id)
    if (changed && id === selectedCampaignId.value) await refresh(true)
  }

  function poll() {
    if (document.visibilityState !== "visible") return
    void pollCampaignChanges()
    void notifications.refreshNotifications()
  }

  onMounted(() => {
    window.addEventListener("focus", poll)
    window.addEventListener("online", poll)
    document.addEventListener("visibilitychange", poll)
    timer = window.setInterval(poll, 15_000)
    poll()
  })
  onBeforeUnmount(() => {
    window.removeEventListener("focus", poll)
    window.removeEventListener("online", poll)
    document.removeEventListener("visibilitychange", poll)
    window.clearInterval(timer)
  })

  watch([selectedCampaignId, auth.isAuthenticated], () => {
    concurrency.dismissNotice()
    void pollCampaignChanges()
  })
  watch(
    [auth.isAuthenticated, () => auth.user.value?.id, () => auth.user.value?.systemRole],
    () => void notifications.refreshNotifications(),
  )
  watch(concurrency.hasNotice, () => { refreshFailed.value = false })

  return { refreshFailed, refreshCurrentView: () => refresh(false) }
}
