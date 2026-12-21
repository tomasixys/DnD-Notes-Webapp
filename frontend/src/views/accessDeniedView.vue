<script setup lang="ts">
import { RouterLink, useRoute } from "vue-router"
import { useAuthStore } from "@/stores/authStore"

const route = useRoute()
const auth = useAuthStore()
</script>

<template>
  <main class="auth-page">
    <section class="auth-card">
      <h1>Access denied</h1>
      <p v-if="route.query.reason === 'campaign'">
        This campaign is unavailable. Check the link or ask the campaign owner for access.
      </p>
      <p v-else>
        {{ auth.lastFailure.value?.message
          ?? "Your account does not have permission for that operation."
        }}
      </p>
      <RouterLink class="button-link" to="/dashboard">
        Return to dashboard
      </RouterLink>
    </section>
  </main>
</template>
