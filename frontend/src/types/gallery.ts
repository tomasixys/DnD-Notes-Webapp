import type { LinkedMap } from "./maps"

export type ImageParent = "session" | "person" | "location" | "faction"

export type GalleryEntry = {
  url: string
  caption: string
  source: string
  parentType: ImageParent | null
  parentId: number | null
  character: boolean
  canDelete: boolean
}

export type GalleryRead = {
  maps: LinkedMap[]
  images: GalleryEntry[]
  canUpload: boolean
}
