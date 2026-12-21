<script setup lang="ts">
import ConfirmationPopup from "@/components/ConfirmationPopup.vue"
import { answerConfirmation, pendingConfirmation } from "@/composables/useConfirmation"
import { computed, watch } from "vue"
import { RouterView, useRoute } from "vue-router"
import { useCampaignStore } from "@/stores/campaignStore"
import AppHeader from "@/components/AppHeader.vue"
import ConcurrencyNotice from "@/components/ConcurrencyNotice.vue"
import { useConcurrencyStore } from "@/stores/concurrencyStore"
import { useAppRefresh } from "@/composables/useAppRefresh"

const route = useRoute()
const { selectedCampaignId } = useCampaignStore()
watch(() => route.fullPath, () => answerConfirmation(false), { flush: "sync" })
const concurrency = useConcurrencyStore()
const { refreshCurrentView, refreshFailed } = useAppRefresh()

const isAuthPage = computed(() => route.meta.authPage === true)
const isAccountPage = computed(() => route.meta.accountPage === true)

</script>

<template>
  <RouterView v-if="isAuthPage" />

  <div v-else id="app-shell">
    <AppHeader />
    <ConfirmationPopup
      v-if="pendingConfirmation"
      :title="pendingConfirmation.title"
      :message="pendingConfirmation.message"
      :confirm-text="pendingConfirmation.confirmText"
      @cancel="answerConfirmation(false)"
      @confirm="answerConfirmation(true)"
    />

    <ConcurrencyNotice
      v-if="concurrency.hasNotice.value && !isAccountPage"
      :refresh-failed="refreshFailed"
      @refresh="refreshCurrentView"
    />

    <div id="main">
      <main id="app-content">
        <RouterView :key="`${selectedCampaignId}-${concurrency.viewRevision.value}`" />
      </main>
    </div>
  </div>
</template>
