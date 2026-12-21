<script setup lang="ts">
import { announce } from "@/composables/useOperation"
import { useConfirmation } from "@/composables/useConfirmation"
import { ref, watch } from "vue"

import { DeleteAPI, isApiFailure, PostAPI, PutAPI } from "@/apihelpers"
import TagInput from "@/components/TagInput.vue"
import { provideTagSuggestions } from "@/composables/useTagSuggestions"
import ResourceImages from "@/components/ResourceImages.vue"
import IncomingLinks from "@/components/IncomingLinks.vue"
import ResourceTag from "@/components/ResourceTag.vue"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import { useSessionContext } from "@/composables/useSessionContext"
import { useCampaignStore } from "@/stores/campaignStore"
import type {
  DeleteResponseDto,
  SessionDataDto,
  SessionListItemDto,
} from "@/types/DataTransferObjects"
import { withExpectedRevision } from "@/utils/concurrency"

const confirmAction = useConfirmation()
const { selectedCampaignId, adjustCampaignSessionCount } = useCampaignStore()
const { canWriteSharedResources } = useCampaignAuthorization()
const {
  draft,
  beginDraft,
  selectedSession,
  selectedSessionNumber,
  upsertSession,
  removeSession,
  openSession,
  replaceWithFirstSession,
} = useSessionContext()

async function saveSession() {
  const current = draft.value
  if (!current || current.saving || current.campaignId !== selectedCampaignId.value) return
  const { campaignId, target, form } = current
  if (target && target.id !== selectedSession.value?.id) return
  if (!form.title.trim()) {
    current.error = "Enter a session title."
    return
  }
  const payload: SessionDataDto = {
    date: form.date,
    title: form.title.trim(),
    description: form.description.trim(),
    tags: form.tags.split(",").map(tag => tag.trim()).filter(Boolean),
  }
  const endpoint = `campaigns/${campaignId}/sessions`
  current.saving = true
  current.error = ""
  try {
    const response = target
      ? await PutAPI<SessionListItemDto>(
          withExpectedRevision(`${endpoint}/${target.id}`, target.revision),
          payload,
        )
      : await PostAPI<SessionListItemDto>(endpoint, payload)
    if (draft.value !== current || selectedCampaignId.value !== campaignId) return
    if (isApiFailure(response)) {
      current.error = "The session could not be saved."
      return
    }
    announce("Session saved.")
    draft.value = null
    upsertSession(response)
    if (!target) {
      adjustCampaignSessionCount(campaignId, 1)
      await openSession(response.id)
    }
  } finally {
    current.saving = false
  }
}

const deleteError = ref("")
const deleting = ref(false)
watch(selectedSession, () => { deleteError.value = "" })

async function deleteSession() {
  const campaignId = selectedCampaignId.value
  const session = selectedSession.value
  if (!campaignId || !session || deleting.value) return
  if (!await confirmAction("Delete session?", "Delete session", `Delete “${session.title}” and all its rolls and images?`)) return
  deleting.value = true
  try {
    const response = await DeleteAPI<DeleteResponseDto>(
      withExpectedRevision(`campaigns/${campaignId}/sessions/${session.id}`, session.revision),
    )
    if (selectedCampaignId.value !== campaignId) return
    if (isApiFailure(response)) {
      if (session.id === selectedSession.value?.id) {
        deleteError.value = "The session could not be deleted."
      }
      return
    }
    const stillSelected = selectedSession.value?.id === response.deletedId
    announce("Session deleted.")
    removeSession(response.deletedId)
    adjustCampaignSessionCount(campaignId, -1)
    if (stillSelected) await replaceWithFirstSession()
  } finally {
    deleting.value = false
  }
}

provideTagSuggestions(() => draft.value !== null)
</script>

<template>
  <article class="resource-detail-panel">
    <template v-if="canWriteSharedResources && draft">
      <header class="resource-detail-header">
        <p class="resource-detail-kicker">
          {{ !draft.target ? "New session" : "Edit session notes" }}
        </p>
        <h3>
          {{ !draft.target
            ? "New session"
            : `Session ${selectedSessionNumber}` }}
        </h3>
      </header>

      <form class="resource-form" @submit.prevent="saveSession">
        <label>
          Date
          <input :disabled="draft.saving" v-model="draft.form.date" type="date" required />
        </label>
        <label>
          Title
          <input :disabled="draft.saving" v-model="draft.form.title" type="text" placeholder="Session title" required />
        </label>
        <label>
          Notes
          <textarea
            :disabled="draft.saving"
            v-model="draft.form.description"
            rows="12"
            placeholder="Write the session summary here…"
          />
        </label>
        <TagInput
          v-model="draft.form.tags" label="Tags" :disabled="draft.saving"
          placeholder="Gernanti, cult, Nalia"
        />

        <p v-if="draft.error" class="form-error">{{ draft.error }}</p>

        <div class="resource-form-actions">
          <button type="submit" :disabled="draft.saving">
            {{ !draft.target ? "Save session" : "Update session" }}
          </button>
          <button type="button" class="secondary" :disabled="draft.saving" @click="draft = null">
            Cancel
          </button>
        </div>
      </form>
    </template>

    <template v-else-if="selectedSession">
      <header class="resource-detail-header with-actions">
        <div class="resource-detail-title">
          <p class="resource-detail-kicker">
            Session {{ selectedSessionNumber }} · {{ selectedSession.date }}
          </p>
          <h3>{{ selectedSession.title }}</h3>
        </div>

        <div v-if="canWriteSharedResources" class="resource-detail-actions">
          <button type="button" :disabled="deleting" @click="beginDraft()">Add session</button>
          <button type="button" class="secondary" :disabled="deleting" @click="beginDraft(selectedSession)">Edit</button>
          <button type="button" class="danger" :disabled="deleting" @click="deleteSession">Delete</button>
        </div>
      </header>

      <p class="resource-description">
        {{ selectedSession.description || "No notes have been added for this session." }}
      </p>

      <div v-if="selectedSession.tags.length" class="tag-list">
        <ResourceTag
          v-for="tag in selectedSession.tags"
          :key="tag.value"
          :tag="tag"
        />
      </div>
      <ResourceImages type="session" :id="selectedSession.id" />
      <IncomingLinks type="session" :id="selectedSession.id" />
      <p v-if="deleteError" class="form-error">{{ deleteError }}</p>
    </template>

    <div v-else class="character-empty-state">
      <p class="resource-detail-kicker">No sessions yet</p>
      <h3>Add the first session</h3>
      <p class="empty-text">Create a session before adding notes or rolls.</p>
      <button
        v-if="canWriteSharedResources"
        type="button"
        @click="beginDraft()"
      >
        Add session
      </button>
    </div>
  </article>
</template>
