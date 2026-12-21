<script setup lang="ts">
import { computed, ref } from "vue"
import type { InventoryItemDto } from "@/types/DataTransferObjects"
import { itemCategories, type ItemCategory, type ItemRarity } from "@/types/inventoryTypes"
import { displayName, moneyValue, rarityClass } from "@/utils/inventory"

const props = defineProps<{
  items: InventoryItemDto[]
  selectedId?: number
  canWrite: boolean
  editing: boolean
  saving: boolean
}>()
const emit = defineEmits<{ add: [], open: [id: number] }>()

type InventorySort =
  | "rarity_desc"
  | "name_asc"
  | "name_desc"
  | "value_desc"
  | "value_asc"

const rarityRank: Record<ItemRarity, number> = {
  common: 1,
  uncommon: 2,
  rare: 3,
  very_rare: 4,
  legendary: 5,
  artifact: 6,
}

const itemSearch = ref("")
const categoryFilter = ref<ItemCategory | "all">("all")
const itemSort = ref<InventorySort>("rarity_desc")

const filteredItems = computed(() => {
  const query = itemSearch.value.trim().toLocaleLowerCase()

  return props.items
    .filter((item) => {
      const matchesCategory =
        categoryFilter.value === "all" || item.category === categoryFilter.value
      const matchesQuery =
        !query ||
        item.name.toLocaleLowerCase().includes(query) ||
        item.description.toLocaleLowerCase().includes(query)

      return matchesCategory && matchesQuery
    })
    .sort(compareItems)
})

function compareNames(a: InventoryItemDto, b: InventoryItemDto): number {
  return a.name.localeCompare(b.name, undefined, { sensitivity: "base" })
}

function compareItemValues(
  a: InventoryItemDto,
  b: InventoryItemDto,
  direction: "asc" | "desc",
): number {
  if (a.totalValue === null) return b.totalValue === null ? compareNames(a, b) : 1
  if (b.totalValue === null) return -1

  const difference = moneyValue(a.totalValue) - moneyValue(b.totalValue)
  return (direction === "asc" ? difference : -difference) || compareNames(a, b)
}

function compareItems(a: InventoryItemDto, b: InventoryItemDto): number {
  switch (itemSort.value) {
    case "name_asc":
      return compareNames(a, b)
    case "name_desc":
      return -compareNames(a, b)
    case "value_desc":
      return compareItemValues(a, b, "desc")
    case "value_asc":
      return compareItemValues(a, b, "asc")
    default: {
      const rarityDifference =
        (b.rarity ? rarityRank[b.rarity] : 0) -
        (a.rarity ? rarityRank[a.rarity] : 0)
      return rarityDifference || compareNames(a, b)
    }
  }
}
</script>

<template>
  <aside class="resource-list-panel inventory-list-panel">
    <div class="resource-list-header">
      <h3>Items</h3>
      <button
        v-if="canWrite"
        type="button"
        :disabled="editing || saving"
        @click="emit('add')"
      >
        Add item
      </button>
    </div>

    <div class="inventory-filters">
      <input
        v-model="itemSearch"
        type="search"
        aria-label="Search inventory"
        placeholder="Search items..."
      />
      <select v-model="categoryFilter" aria-label="Filter by category">
        <option value="all">All categories</option>
        <option v-for="category in itemCategories" :key="category" :value="category">
          {{ displayName(category) }}
        </option>
      </select>
      <select v-model="itemSort" aria-label="Sort inventory">
        <option value="rarity_desc">Rarity: high–low</option>
        <option value="name_asc">Name: A–Z</option>
        <option value="name_desc">Name: Z–A</option>
        <option value="value_desc">Value: high–low</option>
        <option value="value_asc">Value: low–high</option>
      </select>
    </div>

    <ul v-if="filteredItems.length > 0" class="resource-list">
      <li v-for="item in filteredItems" :key="item.id">
        <button
          type="button"
          class="resource-list-item inventory-list-item"
          :class="{ selected: !editing && selectedId === item.id }"
          :disabled="saving"
          @click="emit('open', item.id)"
        >
          <span class="item-list-meta-row">
            <span class="item-list-meta">
              <span>{{ displayName(item.category) }}</span>
              <span class="item-separator">·</span>
              <span
                v-if="item.rarity"
                class="rarity-label"
                :class="rarityClass(item.rarity)"
              >
                {{ displayName(item.rarity) }}
              </span>
              <span v-else class="rarity-label rarity-none">Unrated</span>
              <span class="item-separator">·</span>
              <span class="item-total-value">
                {{ item.totalValue ? `${item.totalValue.amount} gp total` : "Unvalued" }}
              </span>
            </span>
            <span class="item-quantity">×{{ item.quantity }}</span>
          </span>
          <span class="item-name-row">
            <span class="resource-list-title">{{ item.name }}</span>
            <span class="item-separator">·</span>
            <span class="item-unit-value">
              {{
                item.unitValue
                  ? `${item.unitValue.amount} ${item.unitValue.denomination} each`
                  : "No value assigned"
              }}
            </span>
          </span>
        </button>
      </li>
    </ul>

    <p v-else class="empty-text">
      {{ items.length === 0 ? "No items have been added yet." : "No items match these filters." }}
    </p>
  </aside>
</template>

<style scoped>
@import "./rarity.css";

.inventory-list-panel {
  width: 100%;
  max-width: none;
}

.inventory-filters {
  display: grid;
  grid-template-columns: minmax(10rem, 1fr) minmax(9rem, 0.42fr) minmax(10rem, 0.46fr);
  gap: 0.5rem;
  margin-bottom: 0.75rem;
}

.inventory-filters input,
.inventory-filters select {
  padding: 0.55rem 0.65rem;
}

.inventory-list-item {
  grid-template-columns: 1fr;
  gap: 0.15rem;
  padding: 0.6rem 0.7rem;
}

.item-list-meta-row,
.item-name-row {
  display: flex;
  align-items: center;
  min-width: 0;
}

.item-list-meta-row {
  justify-content: space-between;
  gap: 0.75rem;
}

.item-list-meta {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: 0.3rem;
  color: var(--color-text-muted);
  font-size: 0.72rem;
  white-space: nowrap;
}

.item-list-meta > span:first-child {
  color: var(--color-accent-soft);
  font-weight: 700;
}

.item-total-value,
.item-unit-value,
.item-separator {
  color: var(--color-text-muted);
}

.item-quantity {
  flex: 0 0 auto;
  color: var(--color-text-muted);
  font-size: 0.75rem;
}

.item-name-row {
  gap: 0.35rem;
}

.item-name-row .resource-list-title {
  min-width: 0;
  overflow: hidden;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.item-unit-value {
  flex: 0 0 auto;
  font-size: 0.76rem;
}

.inventory-list-item .rarity-label {
  margin-left: 0;
  padding: 0 0.32rem;
  font-size: 0.67rem;
  line-height: 1.3;
}

@media (max-width: 1000px) {
  .inventory-filters {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .inventory-filters input {
    grid-column: 1 / -1;
  }
}

@media (max-width: 760px) {
  .inventory-list-panel {
    position: static;
    max-height: none;
  }
}

@media (max-width: 520px) {
  .inventory-filters {
    grid-template-columns: 1fr;
  }
}
</style>
