<script setup lang="ts">
import { reactive } from "vue"
import TagInput from "@/components/TagInput.vue"
import { provideTagSuggestions } from "@/composables/useTagSuggestions"
import ResourceImages from "@/components/ResourceImages.vue"
import IncomingLinks from "@/components/IncomingLinks.vue"
import ResourceTag from "@/components/ResourceTag.vue"
import { useNamedResources } from "@/composables/useNamedResources"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import type { LocationDto, LocationDataDto } from "@/types/DataTransferObjects"
import { ViewModes } from "@/types/viewTypes"

const { canWriteSharedResources } = useCampaignAuthorization()

const locationForm = reactive({
  name: "",
  type: "",
  parentLocation: "",
  description: "",
  tags: "",
})

const {
  entries: locations, selectedEntry, entryIdFromUrl, viewMode, openEntry,
  load, loading, loadFailed, error, saving, save, remove, canDiscard,
} = useNamedResources<LocationDto>({
  routeName: "Locations",
  resourceType: "location",
  form: locationForm,
  payload: (): LocationDataDto => ({
    name: locationForm.name.trim(),
    type: locationForm.type.trim(),
    parentLocation: locationForm.parentLocation.trim(),
    description: locationForm.description.trim(),
    tags: parseTags(locationForm.tags),
  }),
  deletionWarning: entry => `Delete location “${entry.name}” and its images?`,
})

function resetLocationForm() {
  locationForm.name = ""
  locationForm.type = ""
  locationForm.parentLocation = ""
  locationForm.description = ""
  locationForm.tags = ""
}

function showAddLocationForm() {
  if (saving.value || viewMode.value === ViewModes.Create || !canDiscard()) return
  resetLocationForm()
  viewMode.value = ViewModes.Create
}

function showEditLocationForm() {
  if (!selectedEntry.value) {
    return
  }

  locationForm.name = selectedEntry.value.name
  locationForm.type = selectedEntry.value.type
  locationForm.parentLocation = selectedEntry.value.parentLocation?.label ?? ""
  locationForm.description = selectedEntry.value.description
  locationForm.tags = selectedEntry.value.tags
    .map((tag) => tag.value)
    .join(", ")

  viewMode.value = ViewModes.Edit
}

function cancelLocationForm() {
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
        <h2>Locations</h2>
        <p>Track cities, districts, buildings, rooms, wilderness sites, and other campaign places.</p>
      </div>

      <button
        v-if="canWriteSharedResources"
        type="button"
        :disabled="loading || loadFailed || saving || viewMode === ViewModes.Create"
        @click="showAddLocationForm"
      >
        Add location
      </button>
    </header>

    <p v-if="error" role="alert" class="form-error">{{ error }}</p>
    <p v-if="loading" role="status">Loading locations…</p>
    <div v-else-if="loadFailed" role="alert">
      Could not load locations.
      <button type="button" @click="load">Retry</button>
    </div>
    <div v-else class="resource-layout" :inert="saving">
      <aside class="resource-list-panel">
        <div class="resource-list-header">
          <h3>Location list</h3>
        </div>

        <ul v-if="locations.length > 0" class="resource-list">
          <li
            v-for="location in locations"
            :key="location.id"
          >
            <button
              type="button"
              class="resource-list-item"
              :class="{
                selected:
                  viewMode === ViewModes.Details &&
                  selectedEntry?.id === location.id,
              }"
              @click="openEntry(location.id)"
            >
              <span class="resource-list-kicker">
                {{ location.type || "Location" }}
              </span>

              <span class="resource-list-title">
                {{ location.name }}
              </span>

              <span class="resource-list-meta">
                {{ location.parentLocation?.label || "No parent location" }}
              </span>
            </button>
          </li>
        </ul>

        <p v-else class="empty-text">
          No locations have been registered for this campaign yet.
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
              {{ viewMode === ViewModes.Create ? "New location" : "Edit location" }}
            </p>

            <h3>
              {{ viewMode === ViewModes.Create ? "New Location " : selectedEntry?.name }}
            </h3>
          </header>

          <form
            class="resource-form"
            @submit.prevent="save"
          >
            <label>
              Name
              <input
                v-model="locationForm.name"
                type="text"
                placeholder="Location name"
                required
              />
            </label>

            <label>
              Type
              <input
                v-model="locationForm.type"
                type="text"
                placeholder="City, district, building, room, forest, dungeon..."
              />
            </label>

            <TagInput
              v-model="locationForm.parentLocation" label="Parent location" relationship="location" :exclude-id="viewMode === ViewModes.Edit ? selectedEntry?.id : undefined"
              placeholder="Gernanti, Gernanti Mainland, Academy District..."
            />

            <label>
              Description
              <textarea
                v-model="locationForm.description"
                rows="10"
                placeholder="Write notes about this location here..."
              />
            </label>

            <TagInput
              v-model="locationForm.tags" label="Tags"
              placeholder="city, academy, safehouse, dangerous, noble"
            />

            <div class="resource-form-actions">
              <button type="submit">
                {{ viewMode === ViewModes.Create ? "Save location" : "Update location" }}
              </button>

              <button
                type="button"
                class="secondary"
                @click="cancelLocationForm"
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
                {{ selectedEntry.type || "Location" }}
              </p>

              <h3>{{ selectedEntry.name }}</h3>
            </div>

            <div v-if="canWriteSharedResources" class="resource-detail-actions">
              <button
                type="button"
                class="secondary"
                @click="showEditLocationForm"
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
              <dt>Located in</dt>
              <dd>
                <ResourceTag
                  v-if="selectedEntry.parentLocation"
                  :tag="selectedEntry.parentLocation"
                />
                <template v-else>None registered</template>
              </dd>
            </div>

            <div>
              <dt>People</dt>
              <dd>
                <span v-if="selectedEntry.people.length > 0" class="tag-list">
                  <ResourceTag
                    v-for="person in selectedEntry.people"
                    :key="person.value"
                    :tag="person"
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
          <ResourceImages type="location" :id="selectedEntry.id" />
          <IncomingLinks type="location" :id="selectedEntry.id" />
        </template>

        <p v-else-if="entryIdFromUrl" role="alert">This location is unavailable in this campaign.</p>
        <template v-else>
          <p class="empty-text">
            Select a location from the list or add a new one.
          </p>
        </template>
      </article>
    </div>
  </section>
</template>
