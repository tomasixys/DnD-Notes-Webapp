<script setup lang="ts">
import { useConfirmation } from "@/composables/useConfirmation"
import { ref, watch } from "vue"

import {
  DeleteAPI,
  GetAPI,
  isApiFailure,
  PostAPI,
} from "@/apihelpers"
import { useResourceEditor } from "@/composables/useResourceEditor"
import { useSessionContext } from "@/composables/useSessionContext"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import { useCampaignStore } from "@/stores/campaignStore"
import type {
  CampaignRollDto,
  RollEntryDto,
  RollMutationDto,
  SessionRollDto,
} from "@/types/DataTransferObjects"

const confirmAction = useConfirmation()
const { selectedCampaignId } = useCampaignStore()
const {
  selectedSession,
  selectedSessionNumber,
} = useSessionContext()
const { canWriteSharedResources } = useCampaignAuthorization()

const rollInput = ref<number | null>(null)
const sessionRolls = ref<SessionRollDto | null>(null)
const campaignRollStats = ref<CampaignRollDto | null>(null)
const campaignLoadFailed = ref(false)
const loadFailed = ref(false)
const saving = ref(false)
const writeError = ref("")
let loadGeneration = 0

function formatRollLuck(value: number) {
  return `${(value * 100).toFixed(1)}%`
}

async function fetchCampaignStats() {
  const campaignId = selectedCampaignId.value
  campaignRollStats.value = null
  campaignLoadFailed.value = false
  if (!campaignId) return
  const response = await GetAPI<CampaignRollDto>(
    `campaigns/${campaignId}/rolls/campaign-stats`,
  )
  // A successful write already supplied fresher campaign totals.
  if (selectedCampaignId.value !== campaignId || campaignRollStats.value) return
  if (isApiFailure(response)) campaignLoadFailed.value = true
  else campaignRollStats.value = response
}

async function fetchSessionRolls() {
  const generation = ++loadGeneration
  const campaignId = selectedCampaignId.value
  const sessionId = selectedSession.value?.id
  sessionRolls.value = null
  loadFailed.value = false
  writeError.value = ""
  rollInput.value = null
  if (!campaignId || !sessionId) return
  const response = await GetAPI<SessionRollDto>(
    `campaigns/${campaignId}/rolls/sessions/${sessionId}`,
  )
  if (generation !== loadGeneration) return
  if (isApiFailure(response) || response.sessionId !== sessionId) {
    loadFailed.value = true
    return
  }
  sessionRolls.value = response
}

async function saveRolls(action: "add" | "last" | "clear") {
  const history = sessionRolls.value
  const campaignId = selectedCampaignId.value
  if (!history || !campaignId || saving.value) return
  if (history.sessionId !== selectedSession.value?.id) return
  const roll = Number(rollInput.value)
  if (action === "add" && (!Number.isInteger(roll) || roll < 1 || roll > 20)) return
  if (action !== "add" && !history.rolls.length) return
  if (action === "clear") {
    if (!await confirmAction("Delete rolls?", "Delete rolls", "Delete all your rolls for this session?")) return
  }

  const endpoint = `campaigns/${campaignId}/rolls`
  const sessionEndpoint = `${endpoint}/sessions/${history.sessionId}`
  const query = `?expected_roll_revision=${history.revision}`
  saving.value = true
  writeError.value = ""
  try {
    const response = action === "add"
      ? await PostAPI<RollMutationDto>(endpoint + query, {
          sessionId: history.sessionId, roll,
        } satisfies RollEntryDto)
      : await DeleteAPI<RollMutationDto>(sessionEndpoint + (action === "last" ? "/last" : "") + query)
    if (selectedCampaignId.value !== campaignId) return
    if (isApiFailure(response)) {
      if (sessionRolls.value === history) {
        writeError.value = "Your rolls could not be saved."
      }
      return
    }
    campaignRollStats.value = response.campaignStats
    campaignLoadFailed.value = false
    if (sessionRolls.value !== history) return
    sessionRolls.value = response.sessionStats
    if (action === "add") rollInput.value = null
  } finally {
    saving.value = false
  }
}

watch(selectedCampaignId, fetchCampaignStats, { immediate: true })
watch(
  [selectedCampaignId, () => selectedSession.value?.id],
  fetchSessionRolls,
  { immediate: true },
)

useResourceEditor(() => selectedCampaignId.value && (rollInput.value !== null || saving.value) ? [{
  campaignId: selectedCampaignId.value, resourceType: "rolls", resourceId: null,
}] : [])
</script>

<template>
  <article class="resource-detail-panel">
    <section v-if="selectedSession" class="rolls-section">
      <header class="resource-detail-header">
        <p class="resource-detail-kicker">
          Session {{ selectedSessionNumber }} · {{ selectedSession.date }}
        </p>
        <h3>{{ selectedSession.title }}</h3>
      </header>

      <div v-if="loadFailed" role="alert">
        Could not load rolls.
        <button type="button" @click="fetchSessionRolls">Retry</button>
      </div>
      <p v-else-if="!sessionRolls" role="status">Loading rolls…</p>
      <dl v-else class="resource-facts">
        <div>
          <dt>Your rolls</dt>
          <dd>{{ sessionRolls.rolls.length }}</dd>
        </div>
        <div>
          <dt>Average</dt>
          <dd>{{ sessionRolls.average.toFixed(2) }}</dd>
        </div>
        <div>
          <dt>Roll luck</dt>
          <dd>{{ formatRollLuck(sessionRolls.rollLuck) }}</dd>
        </div>
      </dl>

      <form
        v-if="canWriteSharedResources && sessionRolls"
        class="roll-input-form"
        @submit.prevent="saveRolls('add')"
      >
        <label>
          Add d20 roll
          <input
            v-model.number="rollInput"
            :disabled="saving"
            type="number"
            min="1"
            max="20"
            placeholder="1–20"
            required
          />
        </label>
        <button type="submit" :disabled="saving">Add roll</button>
        <button
          v-if="sessionRolls.rolls.length"
          type="button"
          :disabled="saving"
          @click="saveRolls('last')"
        >
          Delete last roll ({{ sessionRolls.rolls[sessionRolls.rolls.length - 1] }})
        </button>
        <button
          v-if="sessionRolls.rolls.length"
          type="button"
          class="danger"
          :disabled="saving"
          @click="saveRolls('clear')"
        >
          Delete your rolls
        </button>
      </form>
      <p v-if="writeError" role="alert" class="form-error">{{ writeError }}</p>

      <div v-if="sessionRolls?.rolls.length" class="roll-list">
        <span
          v-for="(roll, index) in sessionRolls.rolls"
          :key="index"
          class="roll-pill"
        >
          {{ roll }}
        </span>
      </div>
      <p v-else-if="sessionRolls" class="empty-text">
        You have not registered any rolls for this session yet.
      </p>

      <section
        v-if="sessionRolls?.otherContributors.length"
        class="roll-contributors"
      >
        <header class="resource-detail-header">
          <p class="resource-detail-kicker">Other players</p>
          <h3>Session statistics</h3>
        </header>

        <div class="roll-contributor-list">
          <article
            v-for="contributor in sessionRolls.otherContributors"
            :key="contributor.userId ?? 'legacy'"
            class="roll-contributor-card"
          >
            <h4>{{ contributor.displayName }}</h4>
            <dl class="resource-facts compact">
              <div>
                <dt>Rolls</dt>
                <dd>{{ contributor.numRolls }}</dd>
              </div>
              <div>
                <dt>Average</dt>
                <dd>{{ contributor.average.toFixed(2) }}</dd>
              </div>
              <div>
                <dt>Roll luck</dt>
                <dd>{{ formatRollLuck(contributor.rollLuck) }}</dd>
              </div>
            </dl>
          </article>
        </div>
      </section>
    </section>

    <p v-else class="empty-text">
      Select or create a session before registering rolls.
    </p>

    <section class="rolls-section">
      <header class="resource-detail-header">
        <p class="resource-detail-kicker">Your overall statistics</p>
        <h3>Your campaign rolls</h3>
      </header>

      <div v-if="campaignLoadFailed" role="alert">
        Could not load campaign statistics.
        <button type="button" @click="fetchCampaignStats">Retry</button>
      </div>
      <dl v-else-if="campaignRollStats" class="resource-facts">
        <div>
          <dt>Total rolls</dt>
          <dd>{{ campaignRollStats.numRolls }}</dd>
        </div>
        <div>
          <dt>Average</dt>
          <dd>{{ campaignRollStats.rollAvg.toFixed(2) }}</dd>
        </div>
        <div>
          <dt>Roll luck</dt>
          <dd>{{ formatRollLuck(campaignRollStats.rollLuck) }}</dd>
        </div>
      </dl>
    </section>
  </article>
</template>
