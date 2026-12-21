<script setup lang="ts">
import { announce } from "@/composables/useOperation"
import { useRecentEntries } from "@/stores/recentEntries"
import { useResourceEditor } from "@/composables/useResourceEditor"
import { computed, onBeforeMount, nextTick, ref } from "vue"

import {
  type ApiFailure,
  DeleteAPI,
  GetAPI,
  isApiFailure,
  PatchAPI,
  PostAPI,
} from "@/apihelpers"
import ConfirmationPopup from "@/components/ConfirmationPopup.vue"
import InventoryList from "@/components/inventory/InventoryList.vue"
import ItemEditor from "@/components/inventory/ItemEditor.vue"
import PurseManager from "@/components/inventory/PurseManager.vue"
import { displayName, displayedCurrencyDenominations, formatGold, moneyValue, rarityClass } from "@/utils/inventory"
import { useRouteEntrySelection } from "@/composables/useRouteEntrySelection"
import { useCampaignAuthorization } from "@/composables/useCampaignAuthorization"
import { useCampaignStore } from "@/stores/campaignStore"
import type {
  InventoryDto,
  InventoryItemDataDto,
  InventoryItemDto,
  PurseUpdateDto,
} from "@/types/DataTransferObjects"
import { ViewModes } from "@/types/viewTypes"
import { withExpectedRevision } from "@/utils/concurrency"

const { canWriteSharedResources } = useCampaignAuthorization()
const { selectedCampaignId } = useCampaignStore()

const inventory = ref<InventoryDto | null>(null)
const loading = ref(true)
const pageError = ref("")
const formError = ref("")
const viewMode = ref<ViewModes>(ViewModes.Details)
const showPurseManager = ref(false)
const showDeleteConfirmation = ref(false)
const saving = ref(false)
const editing = computed(() => viewMode.value !== ViewModes.Details || showPurseManager.value)

const items = computed(() => inventory.value?.items ?? [])

const {
  entryIdFromUrl,
  selectedEntry,
  openEntry,
  ensureDefaultEntry,
  replaceWithFirstEntry,
} = useRouteEntrySelection<InventoryItemDto>({
  entries: items,
  routeName: "Inventory",
  onRouteEntryChange: closeEditor,
})

const recent = useRecentEntries()
recent.track("Inventory", () => selectedEntry.value && ({ id: selectedEntry.value.id, title: selectedEntry.value.name }))

const totalFunds = computed(() => moneyValue(inventory.value?.purse.totalValue))
const inventoryValue = computed(() =>
  items.value.reduce(
    (total, item) => total + moneyValue(item.totalValue),
    0,
  ),
)
const totalWealth = computed(() => totalFunds.value + inventoryValue.value)
const unvaluedItemCount = computed(() =>
  items.value.filter((item) => item.totalValue === null).length,
)

const ownerNames = computed(() =>
  inventory.value?.members
    .filter((member) => member.role === "owner")
    .map((member) => member.characterName)
    .join(", ") || "No owner assigned",
)

function inventoryEndpoint(suffix = ""): string {
  return `campaigns/${selectedCampaignId.value}/inventory${suffix}`
}

async function fetchInventory() {
  if (!selectedCampaignId.value) return

  loading.value = true
  pageError.value = ""
  const response = await GetAPI<InventoryDto>(inventoryEndpoint())

  if (isApiFailure(response)) {
    pageError.value = response.message
    loading.value = false
    return
  }

  inventory.value = response
  loading.value = false
  await ensureDefaultEntry()
}

function closeEditor() {
  formError.value = ""
  showDeleteConfirmation.value = false
  showPurseManager.value = false
  viewMode.value = ViewModes.Details
}

function startEditing(mode: ViewModes) {
  formError.value = ""
  viewMode.value = mode
}

async function writeInventory(
  suffix: string,
  send: (url: string) => Promise<InventoryDto | ApiFailure>,
) {
  if (saving.value || !inventory.value || !selectedCampaignId.value) return
  saving.value = true
  formError.value = ""
  try {
    const url = withExpectedRevision(inventoryEndpoint(suffix), inventory.value.revision)
    const response = await send(url)
    if (isApiFailure(response)) {
      formError.value = response.message
      return
    }
    announce("Inventory updated.")
    inventory.value = response
    closeEditor()
    await nextTick()
    return response
  } finally {
    saving.value = false
  }
}

async function saveItem(payload: InventoryItemDataDto) {
  if (viewMode.value === ViewModes.Edit) {
    if (!selectedEntry.value) return
    await writeInventory(`/items/${selectedEntry.value.id}`, url => PatchAPI<InventoryDto>(url, payload))
    return
  }

  const existingIds = new Set(items.value.map(item => item.id))
  const result = await writeInventory("/items", url => PostAPI<InventoryDto>(url, payload))
  const created = result?.items.find(item => !existingIds.has(item.id))
  if (created) await openEntry(created.id, true)
}

async function deleteItem() {
  const item = selectedEntry.value
  if (!item) return
  showDeleteConfirmation.value = false
  const result = await writeInventory(`/items/${item.id}`, url => DeleteAPI<InventoryDto>(url))
  if (result) recent.forget("Inventory", item.id)
  if (result && entryIdFromUrl.value === item.id) await replaceWithFirstEntry()
}

function savePurse(payload: PurseUpdateDto) {
  return writeInventory("/purse", url => PatchAPI<InventoryDto>(url, payload))
}

onBeforeMount(fetchInventory)

useResourceEditor(() => {
  if (!selectedCampaignId.value || !editing.value) return []
  const itemId = viewMode.value === ViewModes.Edit ? selectedEntry.value?.id : null
  return [{
    campaignId: selectedCampaignId.value,
    resourceType: showPurseManager.value ? "purse" : "inventory_item",
    resourceId: (showPurseManager.value ? inventory.value?.id : itemId) ?? null,
    revision: inventory.value?.revision,
  }]
})
</script>

<template>
  <section class="inventory-view">
    <p v-if="loading" class="empty-text">Loading inventory...</p>
    <div v-else-if="pageError" class="form-error">
      {{ pageError }}
      <button type="button" @click="fetchInventory">Retry</button>
    </div>

    <template v-else-if="inventory">
      <header class="inventory-header">
        <div class="inventory-heading">
          <div>
            <h2>{{ inventory.name }}</h2>
            <p>Owned by {{ ownerNames }}</p>
          </div>

          <button
            v-if="canWriteSharedResources"
            type="button"
            :disabled="editing || saving"
            @click="formError = ''; showPurseManager = true"
          >
            Manage purse
          </button>
        </div>

        <div class="wealth-summary" aria-label="Inventory value summary">
          <div>
            <span>Funds</span>
            <strong>{{ formatGold(totalFunds) }}</strong>
          </div>
          <div>
            <span>Inventory value</span>
            <strong>{{ formatGold(inventoryValue) }}</strong>
          </div>
          <div>
            <span>Total wealth</span>
            <strong>{{ formatGold(totalWealth) }}</strong>
          </div>
          <small v-if="unvaluedItemCount > 0">
            {{ unvaluedItemCount }} unvalued
            {{ unvaluedItemCount === 1 ? "item is" : "items are" }} excluded
          </small>
        </div>

        <div class="purse-strip">
          <div
            v-for="denomination in displayedCurrencyDenominations"
            :key="denomination"
            class="coin-balance"
          >
            <span>{{ denomination }}</span>
            <strong>{{ inventory.purse.balances[denomination].toLocaleString() }}</strong>
          </div>
        </div>
      </header>

      <div class="inventory-layout">
        <InventoryList
          :items="items"
          :selected-id="selectedEntry?.id"
          :can-write="canWriteSharedResources"
          :editing="editing"
          :saving="saving"
          @add="startEditing(ViewModes.Create)"
          @open="openEntry"
        />

        <article class="resource-detail-panel inventory-detail-panel">
          <ItemEditor
            v-if="canWriteSharedResources && viewMode !== ViewModes.Details"
            :item="viewMode === ViewModes.Edit ? selectedEntry : null"
            :saving="saving"
            :error="formError"
            @save="saveItem"
            @cancel="closeEditor"
          />
          <template v-else-if="selectedEntry">
            <p v-if="formError && !showPurseManager" class="form-error">{{ formError }}</p>
            <header class="resource-detail-header with-actions">
              <div class="resource-detail-title">
                <p class="resource-detail-kicker">
                  <span>{{ displayName(selectedEntry.category) }}</span>
                  <span
                    v-if="selectedEntry.rarity"
                    class="rarity-label"
                    :class="rarityClass(selectedEntry.rarity)"
                  >
                    {{ displayName(selectedEntry.rarity) }}
                  </span>
                </p>
                <h3>{{ selectedEntry.name }}</h3>
              </div>

              <div v-if="canWriteSharedResources" class="resource-detail-actions">
                <button :disabled="editing || saving" type="button" class="secondary" @click="startEditing(ViewModes.Edit)">Edit</button>
                <button :disabled="editing || saving" type="button" class="danger" @click="showDeleteConfirmation = true">Delete</button>
              </div>
            </header>

            <dl class="item-facts">
              <div><dt>Quantity</dt><dd>{{ selectedEntry.quantity }}</dd></div>
              <div>
                <dt>Unit value</dt>
                <dd>{{ selectedEntry.unitValue ? `${selectedEntry.unitValue.amount} ${selectedEntry.unitValue.denomination}` : "Not valued" }}</dd>
              </div>
              <div>
                <dt>Total value</dt>
                <dd>{{ selectedEntry.totalValue ? `${selectedEntry.totalValue.amount} ${selectedEntry.totalValue.denomination}` : "Not valued" }}</dd>
              </div>
            </dl>

            <p class="resource-description">
              {{ selectedEntry.description || "No description has been added yet." }}
            </p>
          </template>

          <template v-else>
            <div class="inventory-empty-detail">
              <h3>{{ items.length === 0 ? "Your inventory is empty" : "Select an item" }}</h3>
              <p class="empty-text">
                {{ items.length === 0 ? "Add an item to begin cataloguing the party's equipment and valuables." : "Choose an item from the list to see its details." }}
              </p>
              <button
                v-if="items.length === 0 && canWriteSharedResources"
                type="button"
                @click="startEditing(ViewModes.Create)"
              >
                Add first item
              </button>
            </div>
          </template>
        </article>
      </div>
    </template>

    <PurseManager
      v-if="inventory && showPurseManager && canWriteSharedResources"
      :purse="inventory.purse"
      :saving="saving"
      :error="formError"
      @save="savePurse"
      @cancel="closeEditor"
    />

    <ConfirmationPopup
      v-if="
        showDeleteConfirmation
        && selectedEntry
        && canWriteSharedResources
      "
      title="Remove item?"
      :message="`Remove ${selectedEntry.name} from the inventory?`"
      confirm-text="Remove"
      @confirm="deleteItem"
      @cancel="showDeleteConfirmation = false"
    />
  </section>
</template>

<style scoped>
@import "@/components/inventory/rarity.css";

.inventory-view {
  display: grid;
  gap: 1rem;
}

.inventory-header {
  overflow: hidden;
  border: 1px solid var(--color-border);
  border-radius: 1rem;
  background: rgba(255, 255, 255, 0.035);
}

.inventory-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.9rem 1rem 0.65rem;
}

.inventory-heading h2,
.inventory-heading p {
  margin: 0;
}

.inventory-heading h2 {
  font-size: clamp(1.4rem, 2vw, 1.75rem);
}

.inventory-heading p {
  margin-top: 0.15rem;
  color: var(--color-text-muted);
  font-size: 0.85rem;
}

.wealth-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr)) auto;
  align-items: center;
  border-block: 1px solid var(--color-border);
  background: rgba(0, 0, 0, 0.12);
}

.wealth-summary > div {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 0.5rem;
  min-width: 0;
  padding: 0.65rem 1rem;
  border-right: 1px solid var(--color-border);
}

.wealth-summary span,
.wealth-summary small {
  color: var(--color-text-muted);
}

.wealth-summary span {
  font-size: 0.78rem;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.wealth-summary strong {
  color: var(--color-accent-soft);
  white-space: nowrap;
}

.wealth-summary small {
  max-width: 12rem;
  padding: 0 1rem;
  font-size: 0.75rem;
}

.purse-strip {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  min-height: 2.3rem;
}

.coin-balance {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.45rem;
  padding: 0.45rem 0.75rem;
  border-right: 1px solid rgba(255, 255, 255, 0.055);
}

.coin-balance:last-child {
  border-right: 0;
}

.coin-balance span {
  color: var(--color-text-muted);
  font-size: 0.72rem;
  font-weight: 700;
  text-transform: uppercase;
}

.inventory-layout {
  display: grid;
  grid-template-columns: minmax(19rem, 3fr) minmax(22rem, 2fr);
  gap: 1rem;
  align-items: start;
}

.resource-detail-kicker {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.resource-detail-kicker .rarity-label {
  margin-left: 0;
}

.inventory-detail-panel {
  min-height: 28rem;
}

.item-facts {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.75rem;
  margin: 0 0 1.5rem;
}

.item-facts div {
  padding: 0.8rem;
  border: 1px solid var(--color-border);
  border-radius: 0.65rem;
  background: rgba(0, 0, 0, 0.14);
}

.item-facts dt {
  color: var(--color-text-muted);
  font-size: 0.75rem;
  text-transform: uppercase;
}

.item-facts dd {
  margin: 0.25rem 0 0;
  color: var(--color-accent-soft);
  font-weight: 700;
}

.inventory-empty-detail {
  display: grid;
  place-items: center;
  align-content: center;
  min-height: 24rem;
  text-align: center;
}

.inventory-empty-detail h3,
.inventory-empty-detail p {
  margin: 0 0 0.75rem;
}

@media (max-width: 1000px) {
  .inventory-layout {
    grid-template-columns: minmax(16rem, 0.8fr) minmax(0, 1.2fr);
  }

  .wealth-summary {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .wealth-summary small {
    grid-column: 1 / -1;
    max-width: none;
    padding: 0.35rem 1rem;
    text-align: center;
  }
}

@media (max-width: 760px) {
  .inventory-layout {
    grid-template-columns: 1fr;
  }

  .wealth-summary > div {
    display: grid;
    gap: 0.15rem;
    padding-inline: 0.55rem;
    text-align: center;
  }

  .purse-strip {
    overflow-x: auto;
  }

  .coin-balance {
    min-width: 5rem;
  }
}

@media (max-width: 520px) {
  .inventory-heading {
    align-items: flex-start;
  }

  .wealth-summary {
    grid-template-columns: 1fr;
  }

  .wealth-summary > div {
    display: flex;
    justify-content: space-between;
    border-right: 0;
    border-bottom: 1px solid var(--color-border);
    text-align: left;
  }

  .item-facts {
    grid-template-columns: 1fr;
  }
}
</style>
