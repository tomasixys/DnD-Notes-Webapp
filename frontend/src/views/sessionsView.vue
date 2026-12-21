<script setup lang="ts">
import { useRecentEntries } from "@/stores/recentEntries"
import { computed, provide, ref, watch } from "vue"
import { RouterView, useRoute, useRouter } from "vue-router"

import { GetAPI, isApiFailure } from "@/apihelpers"
import { sessionContextKey } from "@/composables/useSessionContext"
import { useSessionDraft } from "@/composables/useSessionDraft"
import { useCampaignStore } from "@/stores/campaignStore"
import type { SessionListItemDto } from "@/types/DataTransferObjects"
import {
  compareByDateDescending,
  removeById,
  upsertById,
} from "@/utils/resourceCollections"

const route = useRoute()
const router = useRouter()
const { selectedCampaignId } = useCampaignStore()

const sessions = ref<SessionListItemDto[]>([])
const loading = ref(false)
const loadFailed = ref(false)
let loadGeneration = 0

const selectedSessionId = computed(() => {
  const rawValue = Array.isArray(route.params.id)
    ? route.params.id[0]
    : route.params.id
  const sessionId = Number(rawValue)
  return Number.isInteger(sessionId) && sessionId > 0 ? sessionId : null
})

const selectedSession = computed(() =>
  sessions.value.find((session) => session.id === selectedSessionId.value) ?? null,
)
const recent = useRecentEntries()
recent.track("SessionNotes", () => selectedSession.value)

const selectedSessionNumber = computed(() => {
  const index = sessions.value.findIndex(
    (session) => session.id === selectedSessionId.value,
  )
  return index === -1 ? null : sessions.value.length - index
})

const showingRolls = computed(() => route.name === "SessionRolls")

function childRouteName() {
  return route.name === "SessionRolls" ? "SessionRolls" : "SessionNotes"
}

async function loadSessions() {
  const generation = ++loadGeneration
  sessions.value = []
  loadFailed.value = false
  loading.value = !!selectedCampaignId.value
  if (!selectedCampaignId.value) return

  const response = await GetAPI<SessionListItemDto[]>(
    `campaigns/${selectedCampaignId.value}/sessions`,
  )
  if (generation !== loadGeneration) return
  loading.value = false
  if (isApiFailure(response) || !Array.isArray(response)) {
    loadFailed.value = true
    return
  }
  sessions.value = [...response].sort(compareByDateDescending)
}

function upsertSession(session: SessionListItemDto) {
  sessions.value = upsertById(
    sessions.value,
    session,
    compareByDateDescending,
  )
}

function removeSession(sessionId: number) {
  recent.forget("SessionNotes", sessionId)
  sessions.value = removeById(sessions.value, sessionId)
}

async function openSession(sessionId: number, replace = false) {
  if (selectedSessionId.value === sessionId) return

  const destination = {
    name: childRouteName(),
    params: { id: sessionId },
  }
  if (replace) await router.replace(destination)
  else await router.push(destination)
}

function selectSession(event: Event) {
  const picker = event.currentTarget as HTMLSelectElement
  const nextId = Number(picker.value)
  // Let the route update the picker only after the draft guard accepts navigation.
  picker.value = String(selectedSession.value?.id ?? "")
  void openSession(nextId)
}

async function replaceWithFirstSession() {
  if (route.name !== "SessionNotes" && route.name !== "SessionRolls") return
  await router.replace({
    name: childRouteName(),
    params: { id: sessions.value[0]?.id ?? "" },
  })
}

provide(sessionContextKey, {
  ...useSessionDraft(selectedSessionId),
  selectedSession,
  selectedSessionNumber,
  upsertSession,
  removeSession,
  openSession,
  replaceWithFirstSession,
})

watch(selectedCampaignId, loadSessions, { immediate: true })
watch([selectedSessionId, sessions], ([id, list]) => {
  if (route.name !== "SessionNotes" && route.name !== "SessionRolls") return
  if (id === null && list.length) void openSession(list[0].id, true)
})
</script>

<template>
  <section class="resource-view">
    <header class="view-header">
      <div class="view-header-copy">
        <h2>Sessions</h2>
        <p>
          {{ showingRolls
            ? "Track d20 rolls for the selected session."
            : "Review and maintain session notes for the active campaign." }}
        </p>
      </div>
    </header>

    <p v-if="loading" role="status">Loading sessions…</p>
    <div v-else-if="loadFailed" role="alert">
      Could not load sessions.
      <button type="button" @click="loadSessions">Retry</button>
    </div>
    <div v-else class="resource-layout">
      <select
        v-if="sessions.length"
        class="session-picker"
        aria-label="Select session"
        :value="selectedSession?.id ?? ''"
        @change="selectSession"
      >
        <option v-if="!selectedSession" value="" disabled>Select session</option>
        <option v-for="(session, index) in sessions" :key="session.id" :value="session.id">
          #{{ sessions.length - index }} · {{ session.title }} · {{ session.date }}
        </option>
      </select>
      <aside class="resource-list-panel" :class="{ 'has-sessions': sessions.length }">
        <div class="resource-list-header">
          <h3>Session list</h3>
          <span>{{ sessions.length }}</span>
        </div>

        <ul v-if="sessions.length" class="resource-list">
          <li v-for="(session, index) in sessions" :key="session.id">
            <button
              type="button"
              class="resource-list-item"
              :class="{ selected: selectedSession?.id === session.id }"
              @click="openSession(session.id)"
            >
              <span class="resource-list-kicker">
                Session #{{ sessions.length - index }}
              </span>
              <span class="resource-list-meta">{{ session.date }}</span>
              <span class="resource-list-title">{{ session.title }}</span>
            </button>
          </li>
        </ul>

        <p v-else class="empty-text">
          No sessions have been registered for this campaign yet.
        </p>
      </aside>

      <p v-if="selectedSessionId !== null && !selectedSession" role="alert">
        This session is unavailable in the selected campaign.
      </p>
      <RouterView v-else />
    </div>
  </section>
</template>

<style scoped>
.session-picker {
  display: none;
}

@media (max-width: 900px) {
  .session-picker {
    display: block;
    appearance: auto;
    min-width: 0;
    text-overflow: ellipsis;
  }

  .resource-list-panel.has-sessions {
    display: none;
  }

  .resource-layout {
    grid-template-columns: minmax(0, 1fr);
    min-width: 0;
  }
}
</style>
