import { computed, watch } from "vue"
import { useRoute } from "vue-router"
import { useAuthStore } from "@/stores/authStore"
import { useCampaignStore } from "@/stores/campaignStore"

export const recentLabels = {
  SessionNotes: "Session",
  SessionRolls: "Rolls",
  People: "Person",
  Locations: "Location",
  Factions: "Faction",
  Inventory: "Item",
}
type Destination = keyof typeof recentLabels
type RecentEntry = { name: Destination, id: number, title: string }

function sameEntry(entry: RecentEntry, name: Destination, id: number) {
  const session = entry.name.startsWith("Session") && name.startsWith("Session")
  return entry.id === id && (entry.name === name || session)
}

// Only shared titles and identifiers belong here. Never retain note bodies,
// private character entries, arbitrary URL parameters or search strings.
export function useRecentEntries() {
  const { user } = useAuthStore()
  const { selectedCampaignId } = useCampaignStore()
  const key = computed(() => `recent:${user.value?.id}:${selectedCampaignId.value}`)

  function read(): RecentEntry[] {
    if (!user.value || !selectedCampaignId.value) return []
    try {
      const entries = JSON.parse(sessionStorage.getItem(key.value) ?? "[]")
      return entries.filter((item: RecentEntry) =>
        item && Object.prototype.hasOwnProperty.call(recentLabels, item.name)
        && Number.isSafeInteger(item.id) && item.id > 0 && typeof item.title === "string",
      ).slice(0, 5)
    } catch {
      return []
    }
  }

  function write(entries: RecentEntry[]) {
    if (!user.value || !selectedCampaignId.value) return
    try {
      sessionStorage.setItem(key.value, JSON.stringify(entries.slice(0, 5)))
    } catch {
      // Browsing still works when storage is unavailable.
    }
  }

  function forget(name: Destination, id: number) {
    write(read().filter(entry => !sameEntry(entry, name, id)))
  }

  function track(scope: Destination, getEntry: () => { id: number, title: string } | null) {
    const route = useRoute()
    watch([getEntry, () => route.name], ([entry, name]) => {
      if (!entry || typeof name !== "string" || !Object.prototype.hasOwnProperty.call(recentLabels, name)
        || route.query.campaign !== String(selectedCampaignId.value)
        || String(entry.id) !== route.params.id) return
      if (name !== scope && !(scope === "SessionNotes" && name === "SessionRolls")) return
      const destination = name as Destination
      write([
        { name: destination, id: entry.id, title: entry.title },
        ...read().filter(item => !sameEntry(item, destination, entry.id)),
      ])
    }, { immediate: true, flush: "post" })
  }

  return { read, track, forget }
}
