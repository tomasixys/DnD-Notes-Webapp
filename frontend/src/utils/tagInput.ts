import type { TagSuggestion } from "@/types/tagTypes"

export type RelationshipField = "location" | "faction"

function normalize(value: string) {
  return value.trim().replace(/\s+/g, " ").toLowerCase()
}

export function activeTag(text: string, caret: number, single: boolean) {
  const start = single || caret === 0 ? 0 : text.lastIndexOf(",", caret - 1) + 1
  const comma = single ? -1 : text.indexOf(",", caret)
  const end = comma === -1 ? text.length : comma
  const other = text.slice(0, start) + text.slice(end)
  const used = new Set(other.split(",").map(value => normalize(value).replace(/\s*:\s*/, ":")))
  return { start, end, used, query: normalize(text.slice(start, end)).replace(/\s*:\s*/, ":") }
}

export function matchTags(
  entries: TagSuggestion[],
  token: ReturnType<typeof activeTag>,
  relationship?: RelationshipField,
  excludeId?: number,
) {
  const matches = []
  for (const entry of entries) {
    const type = entry.referenceType
    if (relationship && (type !== relationship || entry.referenceId === excludeId)) continue
    if (!relationship && entry.label.includes(",")) continue
    const typed = type ? type + ":" + entry.label : entry.label
    const value = relationship ? entry.label : typed
    if (token.used.has(normalize(value))) continue
    const label = normalize(entry.label)
    const full = normalize(typed)
    const query = token.query
    const rank = label === query || full === query ? 0
      : label.startsWith(query) || full.startsWith(query) ? 1
      : label.includes(query) || full.includes(query) ? 2 : -1
    if (rank >= 0) matches.push({ ...entry, value, rank })
  }
  return matches.sort((a, b) => a.rank - b.rank).slice(0, 8)
}
