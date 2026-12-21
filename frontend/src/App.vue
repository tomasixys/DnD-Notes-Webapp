<script setup lang="ts">
import { computed } from "vue"
import { RouterView, useRoute } from "vue-router"
import AppHeader from "@/components/AppHeader.vue"
import ConcurrencyNotice from "@/components/ConcurrencyNotice.vue"
import { useConcurrencyStore } from "@/stores/concurrencyStore"
import { useAppRefresh } from "@/composables/useAppRefresh"

const route = useRoute()
const concurrency = useConcurrencyStore()
const { refreshCurrentView, refreshFailed } = useAppRefresh()

const isAuthPage = computed(() => route.meta.authPage === true)
const isAccountPage = computed(() => route.meta.accountPage === true)

</script>

<template>
  <RouterView v-if="isAuthPage" />

  <div v-else id="app-shell">
    <AppHeader />

    <ConcurrencyNotice
      v-if="concurrency.hasNotice.value && !isAccountPage"
      :refresh-failed="refreshFailed"
      @refresh="refreshCurrentView"
    />

    <div id="main">
      <main id="app-content">
        <RouterView :key="concurrency.viewRevision.value" />
      </main>
    </div>
  </div>
</template>
