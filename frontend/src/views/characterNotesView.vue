<script setup lang="ts">
import OperationStatus from "@/components/OperationStatus.vue"
import { announce, useOperation } from "@/composables/useOperation"
import { useConfirmation } from "@/composables/useConfirmation"
import { useDraftGuard } from "@/composables/useDraftGuard"
import { useResourceEditor } from "@/composables/useResourceEditor"
import { computed, reactive, ref, watch } from "vue"
import { RouterLink, useRoute, useRouter } from "vue-router"

import {
  DeleteAPI,
  GetAPI,
  isApiFailure,
  PostAPI,
  PutAPI,
} from "@/apihelpers"
import TagInput from "@/components/TagInput.vue"
import { provideTagSuggestions } from "@/composables/useTagSuggestions"
import IncomingLinks from "@/components/IncomingLinks.vue"
import ResourceTag from "@/components/ResourceTag.vue"
import { useCharacterContext } from "@/composables/useCharacterContext"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import { useAuthStore } from "@/stores/authStore"
import { useCampaignStore } from "@/stores/campaignStore"
import type {
  CampaignMembershipDto,
  CharacterNoteDataDto,
  CharacterNoteDto,
  DeleteResponseDto,
  ResourceGrantPermission,
  ResourceVisibility,
} from "@/types/DataTransferObjects"
import {
  compareByUpdatedAtDescending,
  removeById,
  upsertById,
} from "@/utils/resourceCollections"
import { withExpectedRevision } from "@/utils/concurrency"

const { progress, run } = useOperation()
const confirmAction = useConfirmation()
const props = defineProps<{
  kind: "notes" | "backstory"
}>()

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const { selectedCampaignId } = useCampaignStore()
const { character, loading, errorMessage, loadCharacter } = useCharacterContext()

const entries = ref<CharacterNoteDto[]>([])
const members = ref<CampaignMembershipDto[]>([])
const entriesLoading = ref(false)
const loadFailed = ref(false)
const membersLoading = ref(false)
const membersFailed = ref(false)
const visibilityLabels = {
  campaign: "Campaign",
  restricted: "Restricted",
  private: "Private",
}
const audience = {
  campaign: "Everyone in this campaign can read this entry, including its title and tags.",
  restricted: "Only the entry owner and selected members can read this entry. Writing also requires character editing permission.",
  private: "Only the entry owner can read this entry. Campaign owners do not automatically have access.",
}
const mode = ref<"details" | "create" | "edit">("details")
const requestError = ref("")
let entriesRequestGeneration = 0
let membersCampaignId: number | null = null
const { canWriteCharacter } = useCampaignAuthorization(
  () => character.value?.person.id,
)

const form = reactive({
  title: "",
  content: "",
  tags: "",
  visibility: "campaign" as ResourceVisibility,
  grantPermissions: {} as Record<
    number,
    ResourceGrantPermission | "none"
  >,
})

const routeName = computed(() =>
  props.kind === "notes" ? "CharacterNotes" : "CharacterBackstory",
)
const sectionTitle = computed(() =>
  props.kind === "notes" ? "Notes" : "Backstory",
)
const singularTitle = computed(() =>
  props.kind === "notes" ? "note" : "backstory entry",
)
const sectionDescription = computed(() =>
  props.kind === "notes"
    ? "Keep personal lists, plans, reminders, and anything else your character needs."
    : "Build the character's history through freely named entries such as family, work, and motivation.",
)

const noteIdFromRoute = computed(() => {
  const rawValue = Array.isArray(route.params.noteId)
    ? route.params.noteId[0]
    : route.params.noteId
  const noteId = Number(rawValue)
  return Number.isInteger(noteId) && noteId > 0 ? noteId : null
})

const selectedEntry = computed(() =>
  entries.value.find((entry) => entry.id === noteIdFromRoute.value) ?? null,
)
const formAccessOwnerId = computed(
  () => (
    mode.value === "edit"
      ? selectedEntry.value?.accessOwnerUserId
      : auth.user.value?.id
  ) ?? null,
)
const grantCandidates = computed(() =>
  members.value.filter(
    (member) => member.userId !== formAccessOwnerId.value,
  ),
)

function routeParams(noteId: number | "" = "") {
  return {
    ...(route.params.personId
      ? { personId: route.params.personId }
      : {}),
    ...(noteId === "" ? {} : { noteId }),
  }
}

async function openEntry(noteId: number, replace = false) {
  const destination = {
    name: routeName.value,
    params: routeParams(noteId),
  }
  if (replace) await router.replace(destination)
  else await router.push(destination)
}

async function ensureDefaultEntry() {
  if (noteIdFromRoute.value !== null || entries.value.length === 0) return
  await openEntry(entries.value[0].id, true)
}

function resetForm() {
  form.title = ""
  form.content = ""
  form.tags = ""
  form.visibility = "campaign"
  form.grantPermissions = {}
  requestError.value = ""
}

async function loadMembersForEditor() {
  const campaignId = selectedCampaignId.value
  if (!campaignId || membersCampaignId === campaignId) return
  if (membersLoading.value) return
  membersLoading.value = true
  membersFailed.value = false
  members.value = []
  const response = await GetAPI<CampaignMembershipDto[]>(
    `campaigns/${campaignId}/members`,
  )
  membersLoading.value = false
  if (selectedCampaignId.value !== campaignId) return
  if (!Array.isArray(response)) {
    membersFailed.value = true
    return
  }
  members.value = response
  membersCampaignId = campaignId
}

function showCreateForm() {
  resetForm()
  mode.value = "create"
}

function showEditForm() {
  if (!selectedEntry.value) return
  form.title = selectedEntry.value.title
  form.content = selectedEntry.value.content
  form.tags = selectedEntry.value.tags.map((tag) => tag.value).join(", ")
  form.visibility = selectedEntry.value.visibility
  form.grantPermissions = Object.fromEntries(
    selectedEntry.value.grants.map((grant) => [
      grant.userId,
      grant.permission,
    ]),
  )
  mode.value = "edit"
}

watch([mode, () => form.visibility], ([state, visibility]) => {
  if (state !== "details" && visibility === "restricted") void loadMembersForEditor()
})

function cancelForm() {
  resetForm()
  mode.value = "details"
}

function parseTags(value: string) {
  return value
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean)
}

function setGrant(userId: number, event: Event) {
  const value = (event.target as HTMLSelectElement).value
  if (value === "none") delete form.grantPermissions[userId]
  else if (value === "read" || value === "write") form.grantPermissions[userId] = value
}

function notePayload(): CharacterNoteDataDto {
  return {
    title: form.title.trim(),
    content: form.content.trim(),
    tags: parseTags(form.tags),
    visibility: form.visibility,
    grants: form.visibility === "restricted"
      ? Object.entries(form.grantPermissions)
        .filter(([, permission]) => permission !== "none")
        .map(([userId, permission]) => ({
          userId: Number(userId),
          permission: permission as ResourceGrantPermission,
        }))
      : [],
  }
}

function notesEndpoint() {
  return `campaigns/${selectedCampaignId.value}/characters/${character.value?.person.id}/${props.kind}`
}

async function fetchEntries() {
  loadFailed.value = false
  const requestGeneration = ++entriesRequestGeneration
  entries.value = []
  mode.value = "details"
  requestError.value = ""
  const campaignId = selectedCampaignId.value
  const characterId = character.value?.person.id
  const kind = props.kind
  if (!campaignId || !characterId) {
    entriesLoading.value = false
    return
  }
  entriesLoading.value = true
  const response = await GetAPI<CharacterNoteDto[]>(
    `campaigns/${campaignId}/characters/${characterId}/${kind}`,
  )
  if (requestGeneration !== entriesRequestGeneration) return
  entriesLoading.value = false
  if (isApiFailure(response)) {
    loadFailed.value = true
    requestError.value = `The ${sectionTitle.value.toLowerCase()} could not be loaded.`
    return
  }
  if (!Array.isArray(response)) {
    loadFailed.value = true
    requestError.value = `The ${sectionTitle.value.toLowerCase()} response was invalid.`
    return
  }
  entries.value = response
  await ensureDefaultEntry()
}

async function createEntry() {
  if (!form.title.trim() || !character.value) return
  const response = await run("Saving entry…", () => PostAPI<CharacterNoteDto>(
    notesEndpoint(),
    notePayload(),
  ))
  if (!response) return
  if (isApiFailure(response)) {
    requestError.value = `The ${singularTitle.value} could not be created.`
    return
  }
  announce("Entry saved.")
  const created = response
  entries.value = upsertById(
    entries.value,
    created,
    compareByUpdatedAtDescending,
  )
  mode.value = "details"
  resetForm()
  await openEntry(created.id)
}

async function updateEntry() {
  if (!form.title.trim() || !selectedEntry.value) return
  const current = selectedEntry.value
  const response = await run("Saving changes…", () => PutAPI<CharacterNoteDto>(
    withExpectedRevision(
      `${notesEndpoint()}/${current.id}`,
      current.revision,
    ),
    notePayload(),
  ))
  if (!response) return
  if (isApiFailure(response)) {
    requestError.value = `The ${singularTitle.value} could not be updated.`
    return
  }
  announce("Entry saved.")
  const updated = response
  entries.value = upsertById(
    entries.value,
    updated,
    compareByUpdatedAtDescending,
  )
  mode.value = "details"
  resetForm()
}

async function deleteEntry() {
  if (!selectedEntry.value) return
  const { id: deletedId, revision } = selectedEntry.value
  if (!await confirmAction("Delete entry?", "Delete entry", `Delete ${singularTitle.value} “${selectedEntry.value.title}”?`)) return
  const response = await run("Deleting entry…", () => DeleteAPI<DeleteResponseDto>(
    withExpectedRevision(
      `${notesEndpoint()}/${deletedId}`,
      revision,
    ),
  ))
  if (!response) return
  if (isApiFailure(response)) {
    requestError.value = `The ${singularTitle.value} could not be deleted.`
    return
  }
  announce("Entry deleted.")
  entries.value = removeById(entries.value, response.deletedId)
  const firstEntry = entries.value[0]
  await router.replace({
    name: routeName.value,
    params: routeParams(firstEntry?.id ?? ""),
  })
}

function formatUpdatedAt(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ""
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
  }).format(date)
}

watch(
  [
    selectedCampaignId,
    () => character.value?.person.id,
    () => props.kind,
  ],
  () => void fetchEntries(),
  { immediate: true },
)

watch(noteIdFromRoute, () => {
  mode.value = "details"
})

useDraftGuard(
  () => mode.value !== "details",
  () => form,
  { saving: () => !!progress.value },
)

useResourceEditor(() => selectedCampaignId.value && mode.value !== "details" ? [{
  campaignId: selectedCampaignId.value,
  resourceType: props.kind === "notes" ? "character_note" : "backstory_note",
  resourceId: mode.value === "edit" ? selectedEntry.value?.id ?? null : null,
  revision: selectedEntry.value?.revision,
}] : [])

provideTagSuggestions(() => mode.value !== "details")
</script>

<template>
  <section class="resource-view">
    <header class="view-header with-actions">
      <div class="view-header-copy">
        <h2>{{ sectionTitle }}</h2>
        <p>{{ sectionDescription }}</p>
      </div>
      <button
        v-if="character && canWriteCharacter && mode === 'details' && !entriesLoading && !loadFailed"
        type="button"
        @click="showCreateForm"
      >
        Add {{ singularTitle }}
      </button>
    </header>
    <OperationStatus :label="progress" />

    <article v-if="loading" class="resource-detail-panel">
      <p class="empty-text">Loading character…</p>
    </article>

    <article v-else-if="errorMessage || loadFailed" class="resource-detail-panel">
      <p role="alert" class="form-error">{{ errorMessage || requestError }}</p>
      <button type="button" @click="errorMessage ? loadCharacter() : fetchEntries()">Retry</button>
    </article>

    <article v-else-if="!character" class="resource-detail-panel character-empty-state">
      <p class="empty-text">Create or open a character before adding {{ sectionTitle.toLowerCase() }}.</p>
      <RouterLink
        class="button-link"
        :to="{
          name: 'CharacterOverview',
          query: { campaign: selectedCampaignId },
          params: route.params.personId ? { personId: route.params.personId } : {},
        }"
      >
        Open overview
      </RouterLink>
    </article>

    <article v-else-if="entriesLoading" class="resource-detail-panel">
      <p class="empty-text">Loading {{ sectionTitle.toLowerCase() }}…</p>
    </article>

    <div v-else class="resource-layout">
      <aside class="resource-list-panel">
        <div class="resource-list-header">
          <h3>{{ sectionTitle }} list</h3>
          <span>{{ entries.length }}</span>
        </div>

        <ul v-if="entries.length" class="resource-list">
          <li v-for="entry in entries" :key="entry.id">
            <button
              type="button"
              class="resource-list-item"
              :class="{ selected: selectedEntry?.id === entry.id && mode === 'details' }"
              @click="openEntry(entry.id)"
            >
              <span class="resource-list-kicker">{{ singularTitle }}</span>
              <span class="resource-list-title">{{ entry.title }}</span>
              <span class="resource-list-meta">
                <span class="visibility-badge" :data-visibility="entry.visibility">
                  {{ visibilityLabels[entry.visibility] }}
                </span>
                Updated
                {{ formatUpdatedAt(entry.updatedAt) }}
              </span>
            </button>
          </li>
        </ul>
        <p v-else class="empty-text">No {{ sectionTitle.toLowerCase() }} entries yet.</p>
      </aside>

      <article class="resource-detail-panel">
        <template
          v-if="
            (mode === 'create' && canWriteCharacter)
            || (mode === 'edit' && selectedEntry?.canWrite)
          "
        >
          <header class="resource-detail-header">
            <p class="resource-detail-kicker">
              {{ mode === "create" ? `New ${singularTitle}` : `Edit ${singularTitle}` }}
            </p>
            <h3>{{ mode === "create" ? `Add ${singularTitle}` : selectedEntry?.title }}</h3>
          </header>

          <form
            :inert="!!progress"
            class="resource-form"
            @submit.prevent="mode === 'create' ? createEntry() : updateEntry()"
          >
            <fieldset
              class="visibility-controls"
              :disabled="mode === 'edit' && !selectedEntry?.canManageAccess"
            >
              <legend>Who can read this entry?</legend>
              <label>
                Visibility
                <select v-model="form.visibility">
                  <option value="campaign">Everyone in the campaign</option>
                  <option value="restricted">Selected campaign members</option>
                  <option value="private">Only me</option>
                </select>
              </label>
              <p class="empty-text" aria-live="polite">{{ audience[form.visibility] }}</p>
              <p v-if="mode === 'edit' && !selectedEntry?.canManageAccess">
                You can edit this entry. Only its owner can change sharing.
              </p>
              <div
                v-if="form.visibility === 'restricted'"
                class="grant-list"
              >
                <label
                  v-for="member in grantCandidates"
                  :key="member.userId"
                >
                  <span>
                    {{ member.displayName || member.username }}
                    <small>@{{ member.username }}</small>
                  </span>
                  <select
                    :value="form.grantPermissions[member.userId] ?? 'none'"
                    @change="setGrant(member.userId, $event)"
                    :aria-label="`Access for ${member.username}`"
                  >
                    <option value="none">No access</option>
                    <option value="read">Can read</option>
                    <option value="write">Can write</option>
                  </select>
                </label>
                <p v-if="membersLoading" role="status">Loading members…</p>
                <div v-else-if="membersFailed" role="alert">
                  Could not load members.
                  <button type="button" @click="loadMembersForEditor">Retry</button>
                </div>
                <p v-else-if="!grantCandidates.length" class="empty-text">
                  There are no other members to share with.
                </p>
              </div>
            </fieldset>
            <label>
              Name
              <input v-model="form.title" type="text" required placeholder="Shopping list, family, motivation…" />
            </label>
            <label>
              Notes
              <textarea v-model="form.content" rows="14" placeholder="Write here…" />
            </label>
            <TagInput
              v-model="form.tags" label="Tags"
              placeholder="urgent, person:Nalia, location:Gernanti"
            />
            <p v-if="requestError" class="form-error">{{ requestError }}</p>
            <div class="resource-form-actions">
              <button type="submit">{{ mode === "create" ? "Save" : "Update" }}</button>
              <button type="button" class="secondary" @click="cancelForm">Cancel</button>
            </div>
          </form>
        </template>

        <template v-else-if="selectedEntry">
          <header class="resource-detail-header with-actions">
            <div class="resource-detail-title">
              <p class="resource-detail-kicker">
                <span class="visibility-badge" :data-visibility="selectedEntry.visibility">
                  {{ visibilityLabels[selectedEntry.visibility] }}
                </span>
                Updated {{ formatUpdatedAt(selectedEntry.updatedAt) }}
              </p>
              <h3>{{ selectedEntry.title }}</h3>
            </div>
            <div v-if="selectedEntry.canWrite" class="resource-detail-actions">
              <button type="button" class="secondary" @click="showEditForm">Edit</button>
              <button type="button" class="danger" @click="deleteEntry">Delete</button>
            </div>
          </header>

          <p v-if="requestError" role="alert" class="form-error">{{ requestError }}</p>
          <p class="resource-description">
            {{ selectedEntry.content || "This entry is empty." }}
          </p>
          <p
            v-if="selectedEntry.visibility === 'restricted'"
            class="resource-access-summary"
          >
            Shared with
            {{
              selectedEntry.grants
                .map((grant) => grant.displayName || grant.username)
                .join(", ")
                || "no other campaign members"
            }}.
          </p>
          <div v-if="selectedEntry.tags.length" class="tag-list">
            <ResourceTag
              v-for="tag in selectedEntry.tags"
              :key="tag.value"
              :tag="tag"
            />
          </div>
          <IncomingLinks :type="props.kind === 'notes' ? 'character_note' : 'backstory_note'" :id="selectedEntry.id" />
        </template>

        <p v-else-if="requestError" class="form-error">{{ requestError }}</p>
        <p v-else-if="noteIdFromRoute" role="alert">This entry is unavailable or you do not have access.</p>
        <p v-else class="empty-text">
          Select an entry or add a new {{ singularTitle }}.
        </p>
      </article>
    </div>
  </section>
</template>

<style scoped>
.visibility-badge {
  display: inline-block;
  padding: 0.12rem 0.45rem;
  border-radius: 0.4rem;
  margin-right: 0.3rem;
  background: #284238;
  color: #bcf2d8;
}

.visibility-badge[data-visibility="private"] {
  background: #413152;
  color: #e5d2fa;
}

.visibility-badge[data-visibility="restricted"] {
  background: #523821;
  color: #ffdb9b;
}

.visibility-controls p {
  margin: 0;
}

.visibility-controls {
  min-width: 0;
  display: grid;
  gap: 0.75rem;
  margin: 0;
  padding: 1rem;
  border: 1px solid var(--color-border);
  border-radius: 0.75rem;
}

.visibility-controls:disabled {
  opacity: 0.7;
}

.grant-list {
  display: grid;
  gap: 0.5rem;
}

.grant-list label {
  flex-wrap: wrap;
  overflow-wrap: anywhere;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.grant-list small {
  display: block;
  color: var(--color-text-muted);
}

.grant-list select {
  width: auto;
}

.resource-access-summary {
  color: var(--color-text-muted);
  font-size: 0.9rem;
}
</style>
