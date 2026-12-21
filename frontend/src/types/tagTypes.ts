import type { ResourceType } from "./resourceTypes"

export const tagResolutionStates = [
  "passive",
  "resolved",
  "unresolved",
  "ambiguous",
] as const
export type TagResolutionState = typeof tagResolutionStates[number]

export const relationshipTypes = [
  "associated_with",
  "member_of",
  "located_in",
  "part_of",
  "based_in",
] as const
export type RelationshipType = typeof relationshipTypes[number]

export type TagSuggestion = {
  label: string
  referenceType: ResourceType | null
  referenceId: number | null
  ambiguous: boolean
}

export type IncomingLink = {
  resourceType: ResourceType
  resourceId: number
  label: string
  parentId: number | null
  relationship: RelationshipType
}

export type ResourceLinks = {
  parentId: number | null
  incoming: IncomingLink[]
}

export const resourceLabels: Record<ResourceType, string> = {
  session: "Session",
  person: "Person",
  location: "Location",
  faction: "Faction",
  character_note: "Character note",
  backstory_note: "Backstory",
}
