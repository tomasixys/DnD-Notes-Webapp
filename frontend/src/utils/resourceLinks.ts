import { GetAPI } from "@/apihelpers"
import type { ResourceType } from "@/types/resourceTypes"
import type { ResourceLinks } from "@/types/tagTypes"

const routes: Record<ResourceType, string> = {
  session: "SessionNotes",
  person: "People",
  location: "Locations",
  faction: "Factions",
  character_note: "CharacterNotes",
  backstory_note: "CharacterBackstory",
}

export function isNote(type: ResourceType) {
  return type === "character_note" || type === "backstory_note"
}

export function resourceRoute(
  campaign: number,
  type: ResourceType,
  id: number,
  parentId: number | null,
) {
  return {
    name: routes[type],
    query: { campaign },
    params: isNote(type) ? { personId: parentId ?? "", noteId: id } : { id },
  }
}

export function getResourceLinks(campaign: number, type: ResourceType, id: number) {
  return GetAPI<ResourceLinks>(`campaigns/${campaign}/tags/${type}/${id}/links`)
}
