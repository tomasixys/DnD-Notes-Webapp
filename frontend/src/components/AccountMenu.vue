<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { RouterLink, useRoute, useRouter } from "vue-router"

import { useAccountNotificationStore } from "@/stores/accountNotificationStore"
import { useAuthStore } from "@/stores/authStore"

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const accountNotifications = useAccountNotificationStore()
const isAccountPage = computed(() => route.meta.accountPage === true)
const accountMenuOpen = ref(false)
const accountMenuElement = ref<HTMLElement | null>(null)
const accountMenuButtonElement = ref<HTMLElement | null>(null)

const accountName = computed(() => (
  auth.user.value?.displayName?.trim()
  || auth.user.value?.username?.trim()
  || "User"
))
const accountInitial = computed(() => (
  Array.from(accountName.value)[0]?.toLocaleUpperCase() ?? "?"
))
const hasHostedAccounts = computed(() => (
  auth.authenticationRequired.value
))
const canAdministerServer = computed(() => (
  auth.authenticationRequired.value
  && auth.user.value?.systemRole === "admin"
))
const notificationCount = accountNotifications.notificationCount
const pendingInvitationCount = accountNotifications.pendingInvitationCount
const pendingIssueCount = accountNotifications.pendingIssueCount
const changelogUpdated = accountNotifications.changelogUpdated
const systemRoleChanged = accountNotifications.systemRoleChanged
const accountMenuLabel = computed(() => {
  const base = `Open account menu for ${accountName.value}`
  if (notificationCount.value === 0) return base
  const noun = notificationCount.value === 1 ? "notification" : "notifications"
  return `${base}, ${notificationCount.value} ${noun}`
})
const notificationBadgeLabel = computed(() => (
  notificationCount.value > 99 ? "99+" : String(notificationCount.value)
))

function closeAccountMenu({ restoreFocus = false } = {}) {
  if (!accountMenuOpen.value) {
    return
  }

  accountMenuOpen.value = false
  if (restoreFocus) {
    void nextTick(() => accountMenuButtonElement.value?.focus())
  }
}

function toggleAccountMenu() {
  accountMenuOpen.value = !accountMenuOpen.value
  if (accountMenuOpen.value) {
    void accountNotifications.refreshNotifications()
  }
}

function closeAccountMenuOnOutsideClick(event: PointerEvent) {
  if (
    accountMenuOpen.value
    && event.target instanceof Node
    && !accountMenuElement.value?.contains(event.target)
  ) {
    closeAccountMenu()
  }
}

function closeAccountMenuOnEscape(event: KeyboardEvent) {
  if (event.key === "Escape" && accountMenuOpen.value) {
    closeAccountMenu({ restoreFocus: true })
  }
}

onMounted(() => {
  document.addEventListener("pointerdown", closeAccountMenuOnOutsideClick)
  document.addEventListener("keydown", closeAccountMenuOnEscape)
})
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", closeAccountMenuOnOutsideClick)
  document.removeEventListener("keydown", closeAccountMenuOnEscape)
})

watch(
  () => route.fullPath,
  () => closeAccountMenu(),
)

async function logout() {
  closeAccountMenu()
  await auth.logout()
  await router.replace({ name: "Login" })
}
</script>

<template>
  <div ref="accountMenuElement" class="account-menu">
    <button
      ref="accountMenuButtonElement"
      type="button"
      class="account-avatar"
      :class="{ 'account-avatar-active': isAccountPage }"
      aria-haspopup="menu"
      :aria-expanded="accountMenuOpen"
      aria-controls="account-menu-popover"
      :aria-label="accountMenuLabel"
      :title="accountName"
      @click="toggleAccountMenu"
    >
      <span aria-hidden="true">{{ accountInitial }}</span>
      <span
        v-if="notificationCount"
        class="account-notification-badge"
        aria-hidden="true"
      >
        {{ notificationBadgeLabel }}
      </span>
    </button>

    <div
      v-if="accountMenuOpen"
      id="account-menu-popover"
      class="account-menu-popover"
      role="menu"
      aria-label="Account menu"
    >
      <div class="account-menu-identity">
        <strong>{{ accountName }}</strong>
        <span>
          {{ auth.user.value?.username }}
          <template v-if="auth.user.value?.systemRole === 'admin'">
            &middot; administrator
          </template>
        </span>
      </div>

      <RouterLink class="account-menu-link" role="menuitem" to="/profile">
        <span>Account</span>
        <span v-if="systemRoleChanged" class="account-menu-notification">
          Role changed
        </span>
      </RouterLink>
      <RouterLink
        v-if="hasHostedAccounts"
        class="account-menu-link"
        role="menuitem"
        to="/invitations"
      >
        <span>Invitations</span>
        <span
          v-if="pendingInvitationCount"
          class="account-menu-notification account-menu-notification-count"
        >
          {{ pendingInvitationCount }}
        </span>
      </RouterLink>
      <RouterLink class="account-menu-link" role="menuitem" to="/changelog">
        <span>Changelog</span>
        <span v-if="changelogUpdated" class="account-menu-notification">
          New
        </span>
      </RouterLink>
      <RouterLink
        v-if="hasHostedAccounts"
        class="account-menu-link"
        role="menuitem"
        to="/issues"
      >
        <span>Known issues</span>
        <span
          v-if="pendingIssueCount"
          class="account-menu-notification account-menu-notification-count"
        >
          {{ pendingIssueCount }}
        </span>
      </RouterLink>
      <RouterLink
        v-if="canAdministerServer"
        role="menuitem"
        to="/admin"
      >
        Administration
      </RouterLink>
      <button
        v-if="auth.authenticationRequired.value"
        type="button"
        class="account-menu-signout"
        role="menuitem"
        @click="logout"
      >
        Sign out
      </button>
    </div>
  </div>
</template>
