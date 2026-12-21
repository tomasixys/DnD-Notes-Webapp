<script setup lang="ts">
import { reactive } from "vue"
import TagInput from "@/components/TagInput.vue"
import { provideTagSuggestions } from "@/composables/useTagSuggestions"
import ResourceImages from "@/components/ResourceImages.vue"
import IncomingLinks from "@/components/IncomingLinks.vue"
import ResourceTag from "@/components/ResourceTag.vue"
import { useNamedResources } from "@/composables/useNamedResources"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import type { FactionDto, FactionDataDto } from "@/types/DataTransferObjects"
import { ViewModes } from "@/types/viewTypes"

const { canWriteSharedResources } = useCampaignAuthorization()

const factionForm = reactive({
  name: "",
  type: "",
  location: "",
  description: "",
  tags: "",
})

const {
  entries: factions, selectedEntry, entryIdFromUrl, viewMode, openEntry,
  load, loading, loadFailed, error, saving, save, remove, canDiscard,
} = useNamedResources<FactionDto>({
  routeName: "Factions",
  resourceType: "faction",
  form: factionForm,
  payload: (): FactionDataDto => ({
    name: factionForm.name.trim(),
    type: factionForm.type.trim(),
    location: factionForm.location.trim(),
    description: factionForm.description.trim(),
    tags: parseTags(factionForm.tags),
  }),
  deletionWarning: entry => `Delete faction “${entry.name}” and its images?`,
})

function resetFactionForm() {
  factionForm.name = ""
  factionForm.type = ""
  factionForm.location = ""
  factionForm.description = ""
  factionForm.tags = ""
}

function showAddFactionForm() {
  if (saving.value || viewMode.value === ViewModes.Create || !canDiscard()) return
  resetFactionForm()
  viewMode.value = ViewModes.Create
}

function showEditFactionForm() {
  if (!selectedEntry.value) {
    return
  }

  factionForm.name = selectedEntry.value.name
  factionForm.type = selectedEntry.value.type
  factionForm.location = selectedEntry.value.location?.label ?? ""
  factionForm.description = selectedEntry.value.description
  factionForm.tags = selectedEntry.value.tags
    .map((tag) => tag.value)
    .join(", ")

  viewMode.value = ViewModes.Edit
}

function cancelFactionForm() {
  viewMode.value = ViewModes.Details
}

function parseTags(tags: string) {
  return tags
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean)
}

provideTagSuggestions(() => viewMode.value !== ViewModes.Details)
</script>

<template>
  <section class="resource-view">
    <header class="view-header with-actions">
      <div class="view-header-copy">
        <h2>Factions</h2>
        <p>Track organizations, noble houses, churches, guilds, cults, gangs, and other power groups.</p>
      </div>

      <button
        v-if="canWriteSharedResources"
        type="button"
        :disabled="loading || loadFailed || saving || viewMode === ViewModes.Create"
        @click="showAddFactionForm"
      >
        Add faction
      </button>
    </header>

    <p v-if="error" role="alert" class="form-error">{{ error }}</p>
    <p v-if="loading" role="status">Loading factions…</p>
    <div v-else-if="loadFailed" role="alert">
      Could not load factions.
      <button type="button" @click="load">Retry</button>
    </div>
    <div v-else class="resource-layout" :inert="saving">
      <aside class="resource-list-panel">
        <div class="resource-list-header">
          <h3>Faction list</h3>
        </div>

        <ul v-if="factions.length > 0" class="resource-list">
          <li
            v-for="faction in factions"
            :key="faction.id"
          >
            <button
              type="button"
              class="resource-list-item"
              :class="{
                selected:
                  viewMode === ViewModes.Details &&
                  selectedEntry?.id === faction.id,
              }"
              @click="openEntry(faction.id)"
            >
              <span class="resource-list-kicker">
                {{ faction.type || "Faction" }}
              </span>

              <span class="resource-list-title">
                {{ faction.name }}
              </span>

              <span class="resource-list-meta">
                {{ faction.location?.label || "No location" }}
              </span>
            </button>
          </li>
        </ul>

        <p v-else class="empty-text">
          No factions have been registered for this campaign yet.
        </p>
      </aside>

      <article class="resource-detail-panel">
        <template
          v-if="
            canWriteSharedResources
            && (viewMode === ViewModes.Create || viewMode === ViewModes.Edit)
          "
        >
          <header class="resource-detail-header">
            <p class="resource-detail-kicker">
              {{ viewMode === ViewModes.Create ? "New faction" : "Edit faction" }}
            </p>

            <h3>
              {{ viewMode === ViewModes.Create ? "New Faction " : selectedEntry?.name }}
            </h3>
          </header>

          <form
            class="resource-form"
            @submit.prevent="save"
          >
            <label>
              Name
              <input
                v-model="factionForm.name"
                type="text"
                placeholder="Faction name"
                required
              />
            </label>

            <label>
              Type
              <input
                v-model="factionForm.type"
                type="text"
                placeholder="Arcane order, noble house, church, gang, guild, cult..."
              />
            </label>

            <TagInput
              v-model="factionForm.location" label="Location" relationship="location"
              placeholder="Gernanti, Magic Academy, Mainland, Docks..."
            />

            <label>
              Description
              <textarea
                v-model="factionForm.description"
                rows="10"
                placeholder="Write notes about this faction here..."
              />
            </label>

            <TagInput
              v-model="factionForm.tags" label="Tags"
              placeholder="academy, noble, hostile, ally, cult, political"
            />

            <div class="resource-form-actions">
              <button type="submit">
                {{ viewMode === ViewModes.Create ? "Save faction" : "Update faction" }}
              </button>

              <button
                type="button"
                class="secondary"
                @click="cancelFactionForm"
              >
                Cancel
              </button>
            </div>
          </form>
        </template>

        <template v-else-if="selectedEntry">
          <header class="resource-detail-header with-actions">
            <div class="resource-detail-title">
              <p class="resource-detail-kicker">
                {{ selectedEntry.type || "Faction" }}
              </p>

              <h3>{{ selectedEntry.name }}</h3>
            </div>

            <div v-if="canWriteSharedResources" class="resource-detail-actions">
              <button
                type="button"
                class="secondary"
                @click="showEditFactionForm"
              >
                Edit
              </button>
              <button
                type="button"
                class="danger"
                @click="remove"
              >
                Delete
              </button>
            </div>
          </header>

          <dl class="resource-facts">

            <div>
              <dt>Location</dt>
              <dd>
                <ResourceTag
                  v-if="selectedEntry.location"
                  :tag="selectedEntry.location"
                />
                <template v-else>None registered</template>
              </dd>
            </div>

            <div>
              <dt>Members</dt>
              <dd>
                <span v-if="selectedEntry.members.length > 0" class="tag-list">
                  <ResourceTag
                    v-for="member in selectedEntry.members"
                    :key="member.value"
                    :tag="member"
                  />
                </span>
                <template v-else>None registered</template>
              </dd>
            </div>
          </dl>

          <p class="resource-description">
            {{ selectedEntry.description || "No description has been added yet." }}
          </p>

          <div
            v-if="selectedEntry.tags.length > 0"
            class="tag-list"
          >
            <ResourceTag
              v-for="tag in selectedEntry.tags"
              :key="tag.value"
              :tag="tag"
            />
          </div>
          <ResourceImages type="faction" :id="selectedEntry.id" />
          <IncomingLinks type="faction" :id="selectedEntry.id" />
        </template>

        <p v-else-if="entryIdFromUrl" role="alert">This faction is unavailable in this campaign.</p>
        <template v-else>
          <p class="empty-text">
            Select a faction from the list or add a new one.
          </p>
        </template>
      </article>
    </div>
  </section>
</template>
