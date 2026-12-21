import type { ImageParent } from "./gallery"

export const mapCategories = ["World", "Region", "Settlement", "Building", "Dungeon", "Battlemap", "Other"] as const

export type MapTarget = {
  kind: ImageParent
  id: number
  label: string
  character: boolean
}

export type CampaignMap = {
  id: number
  revision: number
  name: string
  category: typeof mapCategories[number]
  description: string
  tags: string[]
  links: MapTarget[]
}

export type LinkedMap = Pick<CampaignMap, "id" | "revision" | "name" | "category">
