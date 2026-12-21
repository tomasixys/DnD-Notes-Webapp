<script setup lang="ts">
import ExpandableImage from "@/components/ExpandableImage.vue"
import OperationStatus from "@/components/OperationStatus.vue"
import { announce, useOperation } from "@/composables/useOperation"
import { useConfirmation } from "@/composables/useConfirmation"
import { useDraftGuard } from "@/composables/useDraftGuard"
import { useResourceEditor } from "@/composables/useResourceEditor"
import { recentLabels, useRecentEntries } from "@/stores/recentEntries"
import { RouterLink, useRouter } from "vue-router"
import { reactive, ref, onBeforeMount, onBeforeUnmount } from "vue"
import type {
  CampaignCapability,
  CampaignsDto,
  DeleteResponseDto,
} from "@/types/DataTransferObjects";
import { ViewModes } from "@/types/viewTypes";
import {
  DeleteAPI,
  DownloadAPI,
  GetAPI,
  isApiFailure,
  PostFormDataAPI,
  PutFormDataAPI,
} from "@/apihelpers";
import { useCampaignStore } from "@/stores/campaignStore";
import { withExpectedRevision } from "@/utils/concurrency";

import { useAuthStore } from "@/stores/authStore"
const { progress, run } = useOperation()
const confirmAction = useConfirmation()
const router = useRouter()
const recentEntries = useRecentEntries().read()
const auth = useAuthStore()

const {
  campaigns,
  selectedCampaignId,
  selectedCampaign,
  selectedCampaignImageUrl,
  setCampaigns,
  upsertCampaign,
  removeCampaign,
} = useCampaignStore()

const defaultCampaigndto: CampaignsDto = {
  revision: 1,
  updatedAt: "",
  id: 0,
  name: "",
  playerCharacter: "",
  description: "",
  sessionCount: 0,
  imageUrl: "",
  bannerImageUrl: "",
  activeCharacterPersonId: null,
  assignedCharacterPersonId: null,
  membershipRole: "owner",
  capabilities: [],
}

const refreshFailed = ref(false)
const requestError = ref("")
const viewMode = ref<ViewModes>(ViewModes.Current)
const newCampaign = reactive<CampaignsDto>({ ...defaultCampaigndto })
const editingCampaignId = ref<number | null>(null)

const newCampaignImageFile = ref<File | null>(null)
const newCampaignBannerFile = ref<File | null>(null)

function campaignCan(
  campaign: CampaignsDto,
  capability: CampaignCapability,
): boolean {
  return campaign.capabilities.includes(capability)
}

function clearNewCampaignForm() {
  Object.assign(newCampaign, defaultCampaigndto)
  newCampaignImageFile.value = null
  newCampaignBannerFile.value = null
}

let active = true
onBeforeMount(fetchCampaigns)
onBeforeUnmount(() => { active = false })

function showCurrentCampaign() {
  viewMode.value = ViewModes.Current
}

function showCampaignList() {
  viewMode.value = ViewModes.Selection
}

function showNewCampaignForm() {
  clearNewCampaignForm()
  editingCampaignId.value = null
  viewMode.value = ViewModes.Create
}

function showEditCampaignForm(campaignId: number) {
  const campaign = campaigns.value.find(entry => entry.id === campaignId)
  if (!campaign || !campaignCan(campaign, "campaign.update")) return
  editingCampaignId.value = campaignId
  newCampaign.revision = campaign.revision
  newCampaign.name = campaign.name
  newCampaign.playerCharacter = campaign.playerCharacter
  newCampaign.description = campaign.description
  newCampaignImageFile.value = null
  newCampaignBannerFile.value = null

  viewMode.value = ViewModes.Edit
}

function switchCampaign(campaignId: number) {
  viewMode.value = ViewModes.Current
  void router.push({ name: "Dashboard", query: { campaign: campaignId } })
}

async function submitCampaign() {
  requestError.value = ""
  if (viewMode.value === ViewModes.Create) {
    await createCampaign()
    return
  } else if (viewMode.value === ViewModes.Edit) {
    if (editingCampaignId.value === null) {
      requestError.value = "Cannot update campaign: no campaign is being edited"
      return
    }
    await updateCampaign(editingCampaignId.value)
  }
}

function buildCampaignFormData(): FormData {
  const formData = new FormData()
  formData.append("name", newCampaign.name.trim())
  formData.append("player_character", newCampaign.playerCharacter.trim())
  formData.append("description", newCampaign.description.trim())

  if (newCampaignImageFile.value) {
    formData.append("image", newCampaignImageFile.value)
  }

  if (newCampaignBannerFile.value) {
    formData.append("banner", newCampaignBannerFile.value)
  }

  return formData
}

async function fetchCampaigns() {
  requestError.value = ""
  refreshFailed.value = false
  const response = await GetAPI<CampaignsDto[]>("campaigns")
  if (!active) return
  if (isApiFailure(response) || !Array.isArray(response)) {
    refreshFailed.value = true
    return
  }
  setCampaigns(response)
  if (String(selectedCampaignId.value ?? "") !== (router.currentRoute.value.query.campaign ?? "")) {
    await router.replace({ name: "Dashboard", query: { campaign: selectedCampaignId.value ?? undefined } })
  }
}

async function createCampaign() {

  if (!newCampaign.name.trim()) return

  const campaign = buildCampaignFormData()

  const response = await run("Creating campaign…", () => PostFormDataAPI<CampaignsDto>(
    "campaigns",
    campaign,
  ))
  if (!response) return
  if (isApiFailure(response)) {
    requestError.value = "Could not create campaign data. " + response.message
    return
  }
  const created = response;
  if (created.id === 0) {
    requestError.value = "Failed to create campaign: Invalid campaign ID returned"
    return
  }

  announce("Campaign created.")
  upsertCampaign(created)
  switchCampaign(created.id)

  clearNewCampaignForm()
}

async function updateCampaign(campaignId: number) {
  if (!newCampaign.name.trim()) return

  const campaign = buildCampaignFormData()
  const currentCampaign = campaigns.value.find(
    (entry) => entry.id === campaignId,
  )
  if (!currentCampaign) return
  campaign.append(
    "expected_revision",
    String(currentCampaign.revision),
  )

  const response = await run("Saving campaign…", () => PutFormDataAPI<CampaignsDto>(
    `campaigns/${campaignId}`,
    campaign,
  ))
  if (!response) return
  if (isApiFailure(response)) {
    requestError.value = "Could not update campaign data. " + response.message
    return
  }
  const updatedCampaign = response;
  announce("Campaign saved.")
  upsertCampaign(updatedCampaign)
  switchCampaign(updatedCampaign.id)

  clearNewCampaignForm()
}

async function deleteCampaign(campaignId: number) {
  requestError.value = ""
  const campaign = campaigns.value.find((entry) => entry.id === campaignId)
  if (!campaign || !campaignCan(campaign, "campaign.delete")) return
  if (!await confirmAction("Delete campaign?", "Delete campaign", `Delete campaign “${campaign.name}” and all associated entries? This cannot be undone.`)) return
  const response = await run("Deleting campaign…", () => DeleteAPI<DeleteResponseDto>(
    withExpectedRevision(
      `campaigns/${campaignId}`,
      campaign.revision,
    ),
  ))
  if (!response) return

  if (isApiFailure(response)) {
    requestError.value = "Could not delete campaign data. " + response.message
    return
  }
  announce("Campaign deleted.")
  removeCampaign(response.deletedId)
  await router.replace({ name: "Dashboard", query: { campaign: selectedCampaignId.value ?? undefined } })
}

async function exportCampaign(campaignId: number) {
  requestError.value = ""
  const response = await run("Exporting backup…", () => DownloadAPI(
    `campaigns/${campaignId}/backup/export`,
  ))
  if (!response) return
  if (isApiFailure(response)) {
    requestError.value = "Could not export campaign data. " + response.message
    return
  }
  announce("Backup download started.")
}

async function importCampaign() {
  requestError.value = ""
  const input = document.createElement("input")
  input.type = "file"
  input.accept = ".backup"
  input.onchange = async (event: Event) => {
    const target = event.target as HTMLInputElement
    const file = target.files?.[0]
    if (!file) return

    const formData = new FormData()
    formData.append("backup", file)

    const response = await run("Importing backup…", () => PostFormDataAPI<CampaignsDto>(
      "campaigns/backup/import",
      formData,
    ))
    if (!response) return
    if (isApiFailure(response)) {
      requestError.value = "Could not import campaign data. " + response.message
      return
    }
    announce("Campaign imported.")
    upsertCampaign(response)
    switchCampaign(response.id)
  }
  input.click()
}

function onCampaignImageSelected(event: Event) {
  const input = event.target as HTMLInputElement
  newCampaignImageFile.value = input.files?.[0] ?? null
}

function onCampaignBannerSelected(event: Event) {
  const input = event.target as HTMLInputElement
  newCampaignBannerFile.value = input.files?.[0] ?? null
}

useDraftGuard(
  () => viewMode.value === ViewModes.Create || viewMode.value === ViewModes.Edit,
  () => newCampaign,
  { saving: () => !!progress.value, hasFile: () => !!newCampaignImageFile.value || !!newCampaignBannerFile.value },
)

useResourceEditor(() => (viewMode.value === ViewModes.Create || viewMode.value === ViewModes.Edit) ? [{
  campaignId: editingCampaignId.value ?? selectedCampaignId.value ?? 0,
  resourceType: "campaign",
  resourceId: editingCampaignId.value,
  revision: newCampaign.revision,
}] : [])
</script>

<template>
  <section class="dashboard-view">
    <header class="view-header">
      <h2>Campaign Dashboard</h2>
      <p>
        {{ selectedCampaign
          ? "Continue playing or switch campaigns."
          : "Choose a campaign or start a new one."
        }}
      </p>
    </header>
    <OperationStatus :label="progress" />
    <div v-if="refreshFailed" role="alert">
      Could not refresh campaigns.
      <button type="button" @click="fetchCampaigns">Retry</button>
    </div>
    <p v-if="requestError" role="alert" class="form-error">{{ requestError }}</p>

    <article v-if="viewMode === ViewModes.Current" class="dashboard-card">
      <template v-if="selectedCampaign">
        <div class="campaign-summary" :class="{ illustrated: selectedCampaignImageUrl }">
          <ExpandableImage
            v-if="selectedCampaignImageUrl"
            class="campaign-image"
            :src="selectedCampaignImageUrl"
            :alt="selectedCampaign.name"
          />

          <div class="campaign-info">
            <h3>{{ selectedCampaign.name }}</h3>
            <div class="play-actions">
              <RouterLink
                class="button-link"
                :to="{ name: 'SessionNotes', params: { id: '' }, query: { campaign: selectedCampaign.id } }"
              >
                {{ selectedCampaign.sessionCount ? "Resume latest session" : "Open sessions" }}
              </RouterLink>
              <RouterLink
                v-if="selectedCampaign.activeCharacterPersonId || selectedCampaign.assignedCharacterPersonId"
                class="button-link"
                :to="{
                  name: 'CharacterOverview',
                  params: { personId: selectedCampaign.activeCharacterPersonId || selectedCampaign.assignedCharacterPersonId },
                  query: { campaign: selectedCampaign.id },
                }"
              >
                My character
              </RouterLink>
            </div>

            <p class="player-character">
              <strong>Player characters:</strong>
              {{ selectedCampaign.playerCharacter || "None registered yet" }}
            </p>

            <p>
              {{ selectedCampaign.description || "No campaign description has been added yet." }}
            </p>

            <p class="session-count">
              <strong>Sessions:</strong>
              {{ selectedCampaign.sessionCount }}
            </p>
            <p class="session-count">
              <strong>Access:</strong>
              {{ selectedCampaign.membershipRole }}
            </p>
          </div>
        </div>

        <nav v-if="recentEntries.length" class="recent-entries" aria-label="Recently opened">
          <h4>Recently opened</h4>
          <RouterLink
            v-for="entry in recentEntries"
            :key="`${entry.name}-${entry.id}`"
            :to="{ name: entry.name, params: { id: entry.id }, query: { campaign: selectedCampaign.id } }"
          >
            <span>{{ recentLabels[entry.name] }}</span>
            {{ entry.title }}
          </RouterLink>
        </nav>

        <div class="dashboard-actions">
          <button type="button" @click="showNewCampaignForm">
            Start new campaign
          </button>

          <button type="button" class="secondary" @click="showCampaignList">
            Campaign list
          </button>
        </div>
      </template>

      <template v-else>
        <p>No campaign selected.</p>

        <div class="dashboard-actions">
          <button type="button" @click="showNewCampaignForm">
            Start new campaign
          </button>

          <button type="button" class="secondary" @click="showCampaignList">
            Campaign list
          </button>
        </div>
      </template>
    </article>

    <article
      v-else-if="
        viewMode === ViewModes.Create
        || (
          viewMode === ViewModes.Edit
          && editingCampaignId
        )
      "
      class="dashboard-card"
    >
      <h3>{{ viewMode === ViewModes.Create ? "Start new campaign" : "Edit campaign" }}</h3>

      <form :inert="!!progress" class="campaign-form" @submit.prevent="submitCampaign">
        <label>
          Campaign name
          <input
            v-model="newCampaign.name"
            type="text"
            placeholder="Streets of Gernanti"
            required
          />
        </label>

        <label v-if="!auth.authenticationRequired.value">
          Player character
          <input
            v-model="newCampaign.playerCharacter"
            type="text"
            placeholder="Nalia"
          />
        </label>

        <label>
          Campaign description
          <textarea
            v-model="newCampaign.description"
            rows="4"
            placeholder="A short description of the campaign..."
          />
        </label>

        <label>
          Campaign image
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            @change="onCampaignImageSelected"
          />
        </label>
        <label>
          Campaign banner
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            @change="onCampaignBannerSelected"
          />
        </label>

        <div class="dashboard-actions">

          <button type="submit">
           {{ viewMode === ViewModes.Create ?  "Create campaign" : "Update campaign" }}
          </button>

          <button
            type="button"
            class="secondary"
            @click="showCurrentCampaign"
          >
            Cancel
          </button>
        </div>
      </form>
    </article>

    <article :inert="!!progress" v-else-if="viewMode === ViewModes.Selection" class="dashboard-card">
      <h3>Campaign list</h3>

      <ul v-if="campaigns.length > 0" class="campaign-list">
        <li
          v-for="campaign in campaigns"
          :key="campaign.id"
          class="campaign-list-item"
        >
          <div>
            <h4>{{ campaign.name }}
            </h4>
            <small>{{ campaign.playerCharacter }} </small>
            <p>
              {{ campaign.description || "No description." }}
            </p>
            <small>
              {{ campaign.sessionCount }} sessions · {{ campaign.membershipRole }}
            </small>

          </div>

          <div class="campaign-list-actions">
            <button
              v-if="campaignCan(campaign, 'campaign.read')"
              type="button"
              @click="switchCampaign(campaign.id)"
            >
              Select Campaign
            </button>

            <button
              v-if="campaignCan(campaign, 'campaign.update')"
              type="button"
              class="secondary"
              @click="showEditCampaignForm(campaign.id)"
            >
              Edit
            </button>

            <button
              v-if="campaignCan(campaign, 'campaign.export')"
              type="button"
              class="secondary"
              @click="exportCampaign(campaign.id)"
            >
              Export
            </button>

            <button
              v-if="campaignCan(campaign, 'campaign.delete')"
              type="button"
              class="danger"
              @click="deleteCampaign(campaign.id)"
            >
              Delete
            </button>
          </div>
        </li>
      </ul>

      <p v-else>No campaigns have been created yet.</p>

      <div class="dashboard-actions">
        <button
          type="button"
          @click="showNewCampaignForm"
        >
          Start new campaign
        </button>

        <button
          type="button"
          class="secondary"
          @click="importCampaign"
        >
          Import
        </button>

        <button
          type="button"
          class="secondary"
          @click="showCurrentCampaign"
        >
          Back
        </button>
      </div>
    </article>

  </section>
</template>

<style scoped>
.dashboard-view {
  display: grid;
  gap: 1.5rem;
}

.dashboard-card {
  min-width: 0;
  overflow-wrap: anywhere;
  padding: 1.5rem;
  border: 1px solid var(--color-border);
  border-radius: 1rem;
  background: rgba(255, 255, 255, 0.035);
}

.dashboard-card h3 {
  margin-top: 0;
  font-size: 1.5rem;
}

.play-actions,
.recent-entries {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.75rem;
}

.recent-entries span {
  color: var(--color-accent-soft);
}

.recent-entries {
  border-block: 1px solid var(--color-border);
  padding-block: 1rem;
  margin-top: 1rem;
}

.recent-entries h4 {
  flex-basis: 100%;
  margin: 0;
}

.recent-entries a {
  border: 1px solid var(--color-border);
  border-radius: 0.6rem;
  padding: 0.6rem 0.85rem;
  text-decoration: none;
  color: var(--color-text);
  overflow-wrap: anywhere;
}

.recent-entries span {
  display: block;
  font-size: 0.85rem;
}

.recent-entries a:hover {
  border-color: var(--color-accent);
}

.campaign-summary.illustrated {
  display: grid;
  grid-template-columns: minmax(12rem, 20rem) minmax(0, 1fr);
  gap: 1.5rem;
  align-items: start;
}

.campaign-image {
  width: 100%;
  max-height: 14rem;
  object-fit: cover;
  border-radius: 0.8rem;
  border: 1px solid var(--color-border);
}

.campaign-info h3 {
  margin: 0 0 0.75rem;
  font-size: 1.8rem;
}

.player-character,
.session-count {
  color: var(--color-text-muted);
}

.dashboard-actions,
.campaign-list-actions {
  display: flex;
  gap: 0.75rem;
  flex-wrap: wrap;
}

.campaign-list-actions button {
  max-height: 3rem;
}

.dashboard-actions {
  margin-top: 1.5rem;
}

.campaign-form {
  display: grid;
  gap: 1rem;
}

.campaign-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 1rem;
}

.campaign-list-item {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 1rem;
  padding: 1rem;
  border: 1px solid var(--color-border);
  border-radius: 0.75rem;
  background: rgba(0, 0, 0, 0.16);
}

.campaign-list-item h4 {
  margin: 0 0 0.35rem;
}

.campaign-list-item p {
  margin: 0 0 0.5rem;
  color: var(--color-text-muted);
}

.campaign-list-item small {
  color: var(--color-accent-soft);
}

@media (max-width: 800px) {
  .campaign-summary.illustrated {
    grid-template-columns: 1fr;
  }

  .campaign-list-item {
    grid-template-columns: 1fr;
  }
}
</style>
