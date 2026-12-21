<script setup lang="ts">
import { computed, ref, onBeforeUnmount } from "vue"
import { useRoute, useRouter } from "vue-router"

import type { ResourceTagDto } from "@/types/DataTransferObjects"
import { isApiFailure } from "@/apihelpers"
import { resourceLabels } from "@/types/tagTypes"
import { getResourceLinks, isNote, resourceRoute } from "@/utils/resourceLinks"

const props = defineProps<{
  tag: ResourceTagDto
}>()

const route = useRoute()
const router = useRouter()

const resolving = ref(false)
const unavailable = ref(false)
let active = true
onBeforeUnmount(() => { active = false })

const isLinked = computed(() => props.tag.resolutionState === "resolved"
  && props.tag.referenceType !== null && props.tag.referenceId !== null)
const kind = computed(() => props.tag.referenceType ? resourceLabels[props.tag.referenceType] : "")
const title = computed(() => {
  if (isLinked.value) return `Open ${kind.value}: ${props.tag.label}`
  if (props.tag.resolutionState === "unresolved") return `No matching ${kind.value} found`
  if (props.tag.resolutionState === "ambiguous") return `More than one matching ${kind.value} found`
  return undefined
})

async function openReference() {
  const { referenceType: type, referenceId: id } = props.tag
  const campaign = Number(route.query.campaign)
  if (!type || !id || !campaign || resolving.value) return
  let parentId = null
  if (isNote(type)) {
    // Existing tag records only store the note ID. Resolve its character
    // with the same access checks as the incoming links panel.
    resolving.value = true
    unavailable.value = false
    const result = await getResourceLinks(campaign, type, id)
    resolving.value = false
    if (!active || props.tag.referenceId !== id || props.tag.referenceType !== type) return
    if (isApiFailure(result) || !result.parentId) {
      unavailable.value = true
      return
    }
    parentId = result.parentId
  }
  await router.push(resourceRoute(campaign, type, id, parentId))
}
</script>

<template>
  <button
    v-if="isLinked"
    type="button"
    class="tag tag-link"
    :title="title"
    :aria-label="title"
    :disabled="resolving"
    @click="openReference"
  >
    <small v-if="tag.relationshipType === 'associated_with'">{{ kind }}</small>
    {{ tag.label }}
  </button>

  <span
    v-else
    class="tag"
    :class="{
      'tag-unresolved': tag.resolutionState === 'unresolved',
      'tag-ambiguous': tag.resolutionState === 'ambiguous',
    }"
    :title="title"
  >
    {{ tag.label }}
    <small v-if="tag.resolutionState === 'unresolved'">No match</small>
    <small v-if="tag.resolutionState === 'ambiguous'">Multiple matches</small>
  </span>
  <span v-if="unavailable" role="alert">Could not open this note.</span>
</template>


<style scoped>

.tag {
  gap: 0.35rem;
  max-width: 100%;
  overflow-wrap: anywhere;
  display: inline-flex;
  align-items: center;
  padding: 0.25rem 0.55rem;
  border: 1px solid var(--color-border);
  border-radius: 999px;
  color: var(--color-text-muted);
  background: rgba(0, 0, 0, 0.16);
  font-size: 0.8rem;
  font-weight: 500;
  line-height: 1.2;
}

small {
  font-size: 0.72rem;
  color: var(--color-text-muted);
}

.tag-link {
  border-color: var(--color-accent-dark);
  color: var(--color-accent-soft);
  text-decoration: none;
}

.tag-link:hover,
.tag-link:focus-visible {
  border-color: var(--color-accent);
  background: rgba(201, 137, 63, 0.14);
  color: var(--color-text);
}

.tag-link:focus-visible {
  outline: 2px solid var(--color-accent-soft);
  outline-offset: 2px;
}

.tag-unresolved,
.tag-ambiguous {
  border-style: dashed;
}

.tag-unresolved {
  opacity: 0.72;
}

</style>
