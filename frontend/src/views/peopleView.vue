<script setup lang="ts">
import { reactive } from "vue"
import TagInput from "@/components/TagInput.vue"
import { provideTagSuggestions } from "@/composables/useTagSuggestions"
import ResourceImages from "@/components/ResourceImages.vue"
import IncomingLinks from "@/components/IncomingLinks.vue"
import ResourceTag from "@/components/ResourceTag.vue"
import { useNamedResources } from "@/composables/useNamedResources"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import type { PersonDto, PersonDataDto } from "@/types/DataTransferObjects"
import { ViewModes } from "@/types/viewTypes"
import { RouterLink } from "vue-router"
import { useCampaignStore } from "@/stores/campaignStore"

const { selectedCampaignId, setCampaignActiveCharacter } = useCampaignStore()
const { canWriteSharedResources, canWriteCharacterFor } = useCampaignAuthorization()

const personForm = reactive({
  name: "",
  role: "",
  faction: "",
  location: "",
  description: "",
  tags: "",
})

const {
  entries: people, selectedEntry, entryIdFromUrl, viewMode, openEntry,
  load, loading, loadFailed, error, saving, save, remove, canDiscard,
} = useNamedResources<PersonDto>({
  routeName: "People",
  resourceType: "person",
  form: personForm,
  payload: (): PersonDataDto => ({
    name: personForm.name.trim(),
    role: personForm.role.trim(),
    faction: personForm.faction.trim(),
    location: personForm.location.trim(),
    description: personForm.description.trim(),
    tags: parseTags(personForm.tags),
  }),
  deletionWarning: person => person.characterProfileAvailable
    ? `Delete “${person.name}” and the linked character profile, portrait, images, notes and backstory?`
    : `Delete “${person.name}” and its images?`,
  afterDelete: person => {
    if (person.isActiveCharacter) setCampaignActiveCharacter(person.campaignId, null)
  },
})

function resetPersonForm() {
  personForm.name = ""
  personForm.role = ""
  personForm.faction = ""
  personForm.location = ""
  personForm.description = ""
  personForm.tags = ""
}

function showAddPersonForm() {
  if (saving.value || viewMode.value === ViewModes.Create || !canDiscard()) return
  resetPersonForm()
  viewMode.value = ViewModes.Create
}

function showEditPersonForm() {
  if (!selectedEntry.value) {
    return
  }

  personForm.name = selectedEntry.value.name
  personForm.role = selectedEntry.value.role
  personForm.faction = selectedEntry.value.faction?.label ?? ""
  personForm.location = selectedEntry.value.location?.label ?? ""
  personForm.description = selectedEntry.value.description
  personForm.tags = selectedEntry.value.tags
    .map((tag) => tag.value)
    .join(", ")

  viewMode.value = ViewModes.Edit
}

function cancelPersonForm() {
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
        <h2>People</h2>
        <p>Track player characters, NPCs, contacts, enemies, and other people of interest.</p>
      </div>

      <button
        v-if="canWriteSharedResources"
        type="button"
        :disabled="loading || loadFailed || saving || viewMode === ViewModes.Create"
        @click="showAddPersonForm"
      >
        Add person
      </button>
    </header>

    <p v-if="error" role="alert" class="form-error">{{ error }}</p>
    <p v-if="loading" role="status">Loading people…</p>
    <div v-else-if="loadFailed" role="alert">
      Could not load people.
      <button type="button" @click="load">Retry</button>
    </div>
    <div v-else class="resource-layout" :inert="saving">
      <aside class="resource-list-panel">
        <div class="resource-list-header">
          <h3>People list</h3>
        </div>

        <ul v-if="people.length > 0" class="resource-list">
          <li
            v-for="person in people"
            :key="person.name"
          >
            <button
              type="button"
              class="resource-list-item"
              :class="{
                selected:
                  viewMode === ViewModes.Details &&
                  selectedEntry?.id === person.id,
              }"
              @click="openEntry(person.id)"
            >
              <span class="resource-list-kicker">
                {{ person.isActiveCharacter
                  ? "Active character"
                  : person.characterProfileAvailable
                    ? "Former character"
                    : person.role || "No role"
                }}
              </span>

              <span class="resource-list-title">
                {{ person.name }}
              </span>

              <span class="resource-list-meta">
                {{ person.faction?.label || "No faction" }}
                <template v-if="person.location">
                  · {{ person.location.label }}
                </template>
              </span>
            </button>
          </li>
        </ul>

        <p v-else class="empty-text">
          No people have been registered for this campaign yet.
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
              {{ viewMode === ViewModes.Create ? "New person" : "Edit person" }}
            </p>

            <h3>
              {{ viewMode === ViewModes.Create ? "New Person" : selectedEntry?.name }}
            </h3>
          </header>

          <form
            class="resource-form"
            @submit.prevent="save"
          >
            <label>
              Name
              <input
                v-model="personForm.name"
                type="text"
                placeholder="Person name"
                required
              />
            </label>

            <label>
              Role
              <input
                v-model="personForm.role"
                type="text"
                placeholder="Professor, lookout, priest, enemy, contact..."
              />
            </label>

            <TagInput
              v-model="personForm.faction" label="Faction" relationship="faction"
              placeholder="Dragon Order, Beggars, Talmira's Church..."
            />

            <TagInput
              v-model="personForm.location" label="Location" relationship="location"
              placeholder="Gernanti magic academy, docks, mainland..."
            />

            <label>
              Description
              <textarea
                v-model="personForm.description"
                rows="10"
                placeholder="Write notes about this person here..."
              />
            </label>

            <TagInput
              v-model="personForm.tags" label="Tags"
              placeholder="ally, enemy, academy, recurring"
            />

            <div class="resource-form-actions">
              <button type="submit">
                {{ viewMode === ViewModes.Create ? "Save person" : "Update person" }}
              </button>

              <button
                type="button"
                class="secondary"
                @click="cancelPersonForm"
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
                {{ selectedEntry.role || "Person of interest" }}
              </p>

              <h3>{{ selectedEntry.name }}</h3>
            </div>
            
            <div class="resource-detail-actions">
              <RouterLink
                v-if="selectedEntry.characterProfileAvailable"
                class="button-link"
                :to="{
                  name: 'CharacterOverview',
                  query: { campaign: selectedCampaignId },
                  params: { personId: selectedEntry.id },
                }"
              >
                Open character
              </RouterLink>

              <button
                v-if="
                  selectedEntry.characterProfileAvailable
                    ? canWriteCharacterFor(selectedEntry.id)
                    : canWriteSharedResources
                "
                type="button"
                class="secondary"
                @click="showEditPersonForm"
              >
                Edit
              </button>

              <button
                v-if="
                  selectedEntry.characterProfileAvailable
                    ? canWriteCharacterFor(selectedEntry.id)
                    : canWriteSharedResources
                "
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
              <dt>Faction</dt>
              <dd>
                <ResourceTag
                  v-if="selectedEntry.faction"
                  :tag="selectedEntry.faction"
                />
                <template v-else>None registered</template>
              </dd>
            </div>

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
          <ResourceImages type="person" :id="selectedEntry.id" />
          <IncomingLinks type="person" :id="selectedEntry.id" />
        </template>

        <p v-else-if="entryIdFromUrl" role="alert">This person is unavailable in this campaign.</p>
        <template v-else>
          <p class="empty-text">
            Select a person from the list or add a new one.
          </p>
        </template>
      </article>
    </div>
  </section>
</template>
