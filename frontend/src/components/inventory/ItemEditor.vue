<script setup lang="ts">
import { reactive } from "vue"
import { useDraftGuard } from "@/composables/useDraftGuard"
import type { InventoryItemDataDto, InventoryItemDto } from "@/types/DataTransferObjects"
import { currencyDenominations, itemCategories, itemRarities, type ItemRarity } from "@/types/inventoryTypes"
import { displayName } from "@/utils/inventory"

const props = defineProps<{ item: InventoryItemDto | null, saving: boolean, error: string }>()
const emit = defineEmits<{ save: [payload: InventoryItemDataDto], cancel: [] }>()

const itemForm = reactive({
  name: props.item?.name ?? "",
  description: props.item?.description ?? "",
  category: props.item?.category ?? "equipment",
  rarity: props.item?.rarity ?? "" as ItemRarity | "",
  quantity: props.item?.quantity ?? 1,
  hasValue: props.item?.unitValue != null,
  valueAmount: props.item?.unitValue?.amount ?? "",
  valueDenomination: props.item?.unitValue?.denomination ?? "gp",
})

useDraftGuard(() => true, () => itemForm, { saving: () => props.saving })

function itemPayload(): InventoryItemDataDto {
  return {
    name: itemForm.name.trim(),
    description: itemForm.description.trim(),
    category: itemForm.category,
    rarity: itemForm.rarity || null,
    quantity: itemForm.quantity,
    unitValue: itemForm.hasValue
      ? {
          amount: String(itemForm.valueAmount),
          denomination: itemForm.valueDenomination,
        }
      : null,
  }
}
</script>

<template>
  <header class="resource-detail-header">
    <p class="resource-detail-kicker">
      {{ !item ? "New item" : "Edit item" }}
    </p>
    <h3>{{ !item ? "Add to inventory" : item?.name }}</h3>
  </header>

  <form
    class="resource-form item-form"
    :inert="saving"
    @submit.prevent="emit('save', itemPayload())"
  >
    <label>
      Name
      <input v-model="itemForm.name" type="text" required maxlength="200" />
    </label>

    <div class="form-row three-columns">
      <label>
        Category
        <select v-model="itemForm.category">
          <option v-for="category in itemCategories" :key="category" :value="category">
            {{ displayName(category) }}
          </option>
        </select>
      </label>
      <label>
        Rarity
        <select v-model="itemForm.rarity">
          <option value="">None</option>
          <option v-for="rarity in itemRarities" :key="rarity" :value="rarity">
            {{ displayName(rarity) }}
          </option>
        </select>
      </label>
      <label>
        Quantity
        <input v-model.number="itemForm.quantity" type="number" min="1" step="1" required />
      </label>
    </div>

    <label class="value-toggle">
      <input v-model="itemForm.hasValue" type="checkbox" />
      Assign a unit value
    </label>

    <div v-if="itemForm.hasValue" class="form-row value-fields">
      <label>
        Unit value
        <input v-model="itemForm.valueAmount" type="number" min="0" step="0.01" required />
      </label>
      <label>
        Denomination
        <select v-model="itemForm.valueDenomination">
          <option
            v-for="denomination in currencyDenominations"
            :key="denomination"
            :value="denomination"
          >
            {{ denomination }}
          </option>
        </select>
      </label>
    </div>

    <label>
      Description
      <textarea v-model="itemForm.description" rows="9" />
    </label>

    <p v-if="error" class="form-error">{{ error }}</p>

    <div class="resource-form-actions">
      <button type="submit" :disabled="!itemForm.name.trim()">
        {{ !item ? "Add item" : "Save changes" }}
      </button>
      <button type="button" class="secondary" @click="emit('cancel')">
        Cancel
      </button>
    </div>
  </form>
</template>

<style scoped>
.resource-detail-kicker {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}

.form-row {
  display: grid;
  gap: 0.75rem;
}

.three-columns {
  grid-template-columns: 1fr 1fr 0.7fr;
}

.value-fields {
  grid-template-columns: minmax(0, 1fr) minmax(8rem, 0.4fr);
}

.value-toggle {
  display: flex;
  align-items: center;
  gap: 0.55rem;
  width: fit-content;
}

.value-toggle input {
  width: auto;
}

@media (max-width: 760px) {
  .three-columns,
  .value-fields {
    grid-template-columns: 1fr;
  }
}
</style>
