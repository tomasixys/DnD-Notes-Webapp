<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { RouterLink, useRoute, useRouter } from "vue-router"
import { useCampaignStore } from "@/stores/campaignStore"
import { useAuthStore } from "@/stores/authStore"
import AccountMenu from "@/components/AccountMenu.vue"
import bannerImageDefault from "@/assets/banner.png"

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const {
  selectedCampaignId,
  selectedCampaign,
  selectedCampaignBannerUrl,
} = useCampaignStore()

const campaignQuery = computed(() => selectedCampaignId.value ? { campaign: selectedCampaignId.value } : {})
const campaignName = computed(() => selectedCampaign.value?.name ?? "Campaign Notes")
const mainLinks = [
  { label: "Sessions", to: "/sessions/notes" },
  { label: "People", to: "/people" },
  { label: "Locations", to: "/locations" },
  { label: "Factions", to: "/factions" },
  { label: "Character", to: "/character/overview" },
  { label: "Inventory", to: "/inventory" },
  { label: "Gallery", to: "/gallery" },
]

const currentRouteGroup = computed(() => {
  return route.matched[0]
})

const submenuLinks = computed(() => {
  const children = currentRouteGroup.value?.children ?? []

  return children
    .filter((child) => child.name && child.meta?.showInSubmenu !== false)
    .filter((child) => (
      !child.meta?.hostedOnly || auth.authenticationRequired.value
    ))
    .filter((child) => (
      !child.meta?.capability
      || selectedCampaign.value?.capabilities.includes(child.meta.capability)
    ))
    .map((child) => ({
      name: child.name,
      label: child.meta?.label ?? child.name,
      to: {
        name: child.name,
        query: campaignQuery.value,
        params: {
          ...(route.params.personId
            ? { personId: route.params.personId }
            : {}),
          ...(route.params.id
            ? { id: route.params.id }
            : {}),
        },
      },
    }))
})

const hasSubmenu = computed(() => submenuLinks.value.length > 0)
const activeMainLinkIndex = computed(() => {
  const routeRoot = `/${route.path.split("/").filter(Boolean)[0] ?? ""}`
  return mainLinks.findIndex((link) =>
    link.to === routeRoot || link.to.startsWith(`${routeRoot}/`),
  )
})

const mainNavLinksElement = ref<HTMLElement | null>(null)
const submenuElement = ref<HTMLElement | null>(null)
const submenuNavElement = ref<HTMLElement | null>(null)
const submenuOffset = ref(0)

function updateSubmenuPosition() {
  const mainLink = mainNavLinksElement.value?.querySelector(
    `[data-main-nav-index="${activeMainLinkIndex.value}"]`,
  )
  const submenu = submenuElement.value
  const submenuNav = submenuNavElement.value

  if (!mainLink || !submenu || !submenuNav || menuButton.value?.offsetWidth) {
    submenuOffset.value = 0
    return
  }

  const linkBounds = mainLink.getBoundingClientRect()
  const submenuBounds = submenu.getBoundingClientRect()
  const navWidth = submenuNav.getBoundingClientRect().width
  const submenuStyles = window.getComputedStyle(submenu)
  const paddingLeft = Number.parseFloat(submenuStyles.paddingLeft) || 0
  const paddingRight = Number.parseFloat(submenuStyles.paddingRight) || 0
  const desiredOffset =
    linkBounds.left + linkBounds.width / 2
    - submenuBounds.left
    - paddingLeft
    - navWidth / 2
  const maximumOffset = Math.max(
    0,
    submenuBounds.width - paddingLeft - paddingRight - navWidth,
  )

  submenuOffset.value = Math.round(
    Math.min(Math.max(0, desiredOffset), maximumOffset),
  )
}

function scheduleSubmenuPositionUpdate() {
  void nextTick(updateSubmenuPosition)
}

watch(
  () => [route.path, campaignName.value, submenuLinks.value.length],
  scheduleSubmenuPositionUpdate,
  { flush: "post" },
)

type Panel = "navigation" | "search"
const panel = ref<Panel | null>(null)
const menuButton = ref<HTMLButtonElement | null>(null)
const searchButton = ref<HTMLButtonElement | null>(null)
const searchInput = ref<HTMLInputElement | null>(null)
const searchForm = ref<HTMLFormElement | null>(null)

function closePanel() {
  const trigger = panel.value === "navigation" ? menuButton : searchButton
  panel.value = null
  trigger.value?.focus()
}

function togglePanel(name: Panel) {
  if (panel.value === name) {
    closePanel()
    return
  }
  panel.value = name
  void nextTick(() => {
    if (name === "search") searchInput.value?.focus()
    else mainNavLinksElement.value?.querySelector("a")?.focus()
  })
}

function dismissOutside(event: Event) {
  if (!panel.value || !(event.target instanceof Node)) return
  const navigation = panel.value === "navigation"
  const trigger = navigation ? menuButton.value : searchButton.value
  const content = navigation ? mainNavLinksElement.value : searchForm.value
  if (!trigger?.contains(event.target) && !content?.contains(event.target)) {
    panel.value = null
  }
}

function onResize() {
  if (
    (panel.value === "navigation" && !menuButton.value?.offsetWidth)
    || (panel.value === "search" && !searchButton.value?.offsetWidth)
  ) {
    panel.value = null
  }
  scheduleSubmenuPositionUpdate()
}

watch(() => route.fullPath, () => { panel.value = null })

onMounted(() => {
  document.addEventListener("pointerdown", dismissOutside)
  document.addEventListener("focusin", dismissOutside)
  window.addEventListener("resize", onResize)
  scheduleSubmenuPositionUpdate()
})
onBeforeUnmount(() => {
  document.removeEventListener("pointerdown", dismissOutside)
  document.removeEventListener("focusin", dismissOutside)
  window.removeEventListener("resize", onResize)
})

const searchPhrase = ref("")

const canSearch = computed(() => {
  return (
    selectedCampaignId.value !== null &&
    searchPhrase.value.trim().length > 0
  )
})

watch(selectedCampaignId, () => { searchPhrase.value = "" })
watch(
  () => [route.name, route.query.q, route.query.campaign],
  () => {
    if (route.name !== "Search") return
    const value = Array.isArray(route.query.q) ? route.query.q[0] : route.query.q
    searchPhrase.value = typeof value === "string" ? value : ""
  },
  { immediate: true },
)

async function submitSearch() {
  const query = searchPhrase.value.trim()

  if (!query || !selectedCampaignId.value) {
    return
  }

  /*
   * Preserve type filters when performing another search
   * from the search page. Searches from other views start
   * with all resource types.
   */
  const existingTypes = route.name === "Search" ? route.query.types : undefined

  if (panel.value === "search") closePanel()
  await router.push({
    name: "Search",
    query: {
      q: query,
      campaign: selectedCampaignId.value,
      ...(existingTypes ? { types: existingTypes } : {}),
    },
  })
}

</script>

<template>
  <header id="app-header">
    <nav id="main-nav" aria-label="Main navigation" @keydown.esc="panel && closePanel()">
      <RouterLink class="main-nav-link main-nav-link-home" :to="{ path: '/dashboard', query: campaignQuery }" :title="campaignName">
        <span>{{ campaignName }}</span>
      </RouterLink>

      <button
        ref="menuButton"
        class="nav-toggle secondary"
        type="button"
        aria-controls="campaign-links"
        :aria-expanded="panel === 'navigation'"
        @click="togglePanel('navigation')"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M3 6h18M3 12h18M3 18h18" />
        </svg>
        Menu
      </button>
      <div
        id="campaign-links"
        ref="mainNavLinksElement"
        class="main-nav-links"
        :class="{ 'panel-open': panel === 'navigation' }"
      >
        <RouterLink
          v-for="(link, index) in mainLinks"
          :key="link.to"
          :to="{ path: link.to, query: campaignQuery }"
          class="main-nav-link"
          :class="{ 'main-nav-link-group-active': activeMainLinkIndex === index }"
          :data-main-nav-index="index"
          @click="panel === 'navigation' && closePanel()"
        >
          {{ link.label }}
        </RouterLink>
      </div>

      <button
        ref="searchButton"
        class="search-toggle secondary"
        type="button"
        aria-label="Search campaign"
        aria-controls="campaign-search"
        :aria-expanded="panel === 'search'"
        :disabled="!selectedCampaignId"
        @click="togglePanel('search')"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="10" cy="10" r="7" />
          <path d="m15 15 6 6" />
        </svg>
      </button>
      <form
        id="campaign-search"
        ref="searchForm"
        class="main-search"
        :class="{ 'panel-open': panel === 'search' }"
        role="search"
        aria-label="Search campaign"
        @submit.prevent="submitSearch"
      >
        <input
          ref="searchInput"
          v-model="searchPhrase"
          type="search"
          aria-label="Search phrase"
          :placeholder="
            selectedCampaignId
              ? 'Search campaign...'
              : 'Select a campaign first'
          "
          :disabled="!selectedCampaignId"
        />

        <button
          type="submit"
          :disabled="!canSearch"
        >
          Search
        </button>
      </form>

      <img
        id="nav-banner-graphics"
        :src="selectedCampaignBannerUrl ?? bannerImageDefault"
        alt=""
        aria-hidden="true"
      />

      <AccountMenu />
    </nav>

    <div v-if="hasSubmenu" id="submenu" ref="submenuElement">
      <nav
        ref="submenuNavElement"
        aria-label="Sub navigation"
        :style="{ marginLeft: `${submenuOffset}px` }"
      >
        <ul>
          <li v-for="child in submenuLinks" :key="child.name">
            <RouterLink :to="child.to">
              {{ child.label }}
            </RouterLink>
          </li>
        </ul>
      </nav>
    </div>
  </header>
</template>
