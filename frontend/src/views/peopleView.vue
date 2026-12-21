<script setup lang="ts">
import { useResourceEditor } from "@/composables/useResourceEditor"
import { reactive, ref, onBeforeMount } from "vue"
import { RouterLink } from "vue-router"
import {
  DeleteAPI,
  GetAPI,
  isApiFailure,
  PostAPI,
  PutAPI,
} from "@/apihelpers";
import { useCampaignStore } from "@/stores/campaignStore";
import { ViewModes } from "@/types/viewTypes"
import type {
  DeleteResponseDto,
  PersonDataDto,
  PersonDto,
} from "@/types/DataTransferObjects"
import { useRouteEntrySelection } from "@/composables/useRouteEntrySelection"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import {
  compareByName,
  removeById,
  upsertById,
} from "@/utils/resourceCollections"
import ResourceTag from "@/components/ResourceTag.vue"
import { withExpectedRevision } from "@/utils/concurrency"

const viewMode = ref<ViewModes>(ViewModes.Details)
const people = ref<PersonDto[]>([])
const {
  canWriteSharedResources,
  canWriteCharacterFor,
} = useCampaignAuthorization()

const {
  entryIdFromUrl,
  selectedEntry,
  openEntry,
  ensureDefaultEntry,
  replaceWithFirstEntry,
} = useRouteEntrySelection({
  entries: people,
  routeName: "People",
  onRouteEntryChange: () => {
    viewMode.value = ViewModes.Details
  },
})

const {
  campaigns,
  selectedCampaignId,
  selectedCampaign,
  hasSelectedCampaign,
  setCampaigns,
  setCampaignActiveCharacter,
  selectCampaign,
  clearSelectedCampaign,
} = useCampaignStore()

onBeforeMount(async () => {
  await fetchPeople()
  await ensureDefaultEntry()
})


const personForm = reactive({
  name: "",
  role: "",
  faction: "",
  location: "",
  description: "",
  tags: "",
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

async function fetchPeople() {
  if (!selectedCampaignId.value) {
    console.error("No campaign selected. Cannot fetch people.")
    return
  }

  const response = await GetAPI<PersonDto[]>(
    `campaigns/${selectedCampaignId.value}/people`,
  )
  if (isApiFailure(response)) {
    console.error("Failed to fetch people:", response.error)
    return
  }
  if (!Array.isArray(response)) {
    console.error("Failed to fetch people: Response is not an array")
    return
  }
  people.value = response
}

async function createPerson() {
  const name = personForm.name.trim()
  if (!name || !selectedCampaignId.value) return


  const person: PersonDataDto = {
    name: name,
    role: personForm.role.trim(),
    faction: personForm.faction.trim(),
    location: personForm.location.trim(),
    description: personForm.description.trim(),
    tags: parseTags(personForm.tags),
  }

  const response = await PostAPI<PersonDto>(
    `campaigns/${selectedCampaignId.value}/people`,
    person,
  )
  if (isApiFailure(response)) {
    console.error("Failed to create person:", response.error)
    return
  }
  const createdPerson = response
  people.value = upsertById(
    people.value,
    createdPerson,
    compareByName,
  )
  resetPersonForm()
  await openEntry(createdPerson.id)
}

async function updatePerson() {
  if (!selectedEntry.value || !selectedCampaignId.value) return

  const personId = selectedEntry.value.id
  const name = personForm.name.trim()
  if (!name) return

  const person: PersonDataDto = {
    name: name,
    role: personForm.role.trim(),
    faction: personForm.faction.trim(),
    location: personForm.location.trim(),
    description: personForm.description.trim(),
    tags: parseTags(personForm.tags),
  }

  const response = await PutAPI<PersonDto>(
    withExpectedRevision(
      `campaigns/${selectedCampaignId.value}/people/${personId}`,
      selectedEntry.value.revision,
    ),
    person,
  )
  if (isApiFailure(response)) {
    console.error("Failed to update person:", response.error)
    return
  }
  const updatedPerson = response
  people.value = upsertById(
    people.value,
    updatedPerson,
    compareByName,
  )
  resetPersonForm()
  await openEntry(personId)
}

async function deletePerson() {
  if (!selectedEntry.value || !selectedCampaignId.value) return
  const campaignId = selectedCampaignId.value
  const deletedPersonWasActive = selectedEntry.value.isActiveCharacter

  if (!window.confirm(`Delete “${selectedEntry.value.name}”?${selectedEntry.value.characterProfileAvailable ? " This also deletes the character profile, portrait, notes and backstory." : ""}`)) return
  const response = await DeleteAPI<DeleteResponseDto>(
    withExpectedRevision(
      `campaigns/${campaignId}/people/${selectedEntry.value.id}`,
      selectedEntry.value.revision,
    ),
  )
  if (isApiFailure(response)) {
    console.error("Failed to delete person:", response.error)
    return
  }
  people.value = removeById(people.value, response.deletedId)
  if (deletedPersonWasActive) {
    setCampaignActiveCharacter(campaignId, null)
  }
  await replaceWithFirstEntry()
}


useResourceEditor(() => selectedCampaignId.value && (viewMode.value === ViewModes.Edit || viewMode.value === ViewModes.Create) ? [{
  campaignId: selectedCampaignId.value,
  resourceType: "person",
  resourceId: viewMode.value === ViewModes.Edit ? selectedEntry.value?.id ?? null : null,
  revision: selectedEntry.value?.revision,
}] : [])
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
        @click="showAddPersonForm"
      >
        Add person
      </button>
    </header>

    <div class="resource-layout">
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
            @submit.prevent="viewMode === ViewModes.Create ? createPerson() : updatePerson()"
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

            <label>
              Faction
              <input
                v-model="personForm.faction"
                type="text"
                placeholder="Dragon Order, Beggars, Talmira's Church..."
              />
            </label>

            <label>
              Location
              <input
                v-model="personForm.location"
                type="text"
                placeholder="Gernanti magic academy, docks, mainland..."
              />
            </label>

            <label>
              Description
              <textarea
                v-model="personForm.description"
                rows="10"
                placeholder="Write notes about this person here..."
              />
            </label>

            <label>
              Tags
              <input
                v-model="personForm.tags"
                type="text"
                placeholder="ally, enemy, academy, recurring"
              />
            </label>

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
                @click="deletePerson()"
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
        </template>

        <template v-else>
          <p class="empty-text">
            Select a person from the list or add a new one.
          </p>
        </template>
      </article>
    </div>
  </section>
</template>
