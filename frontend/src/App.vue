<script setup lang="ts">
import { feedback } from "@/composables/useOperation"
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
    <div class="feedback" role="status" aria-atomic="true">{{ feedback }}</div>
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
        <RouterView :key="`${isAccountPage ? 'account' : selectedCampaignId}-${concurrency.viewRevision.value}`" />
      </main>
    </div>
  </div>
</template>

<style scoped>
.feedback:not(:empty) {
  position: fixed;
  bottom: 1rem;
  right: 1rem;
  max-width: calc(100% - 2rem);
  z-index: 9;
  padding: 0.8rem 1rem;
  color: var(--color-text);
  background: var(--color-bg-panel);
  border: 1px solid var(--color-accent);
  border-radius: 0.6rem;
  box-shadow: var(--shadow-soft);
  pointer-events: none;
}
</style>
