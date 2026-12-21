<script setup lang="ts">
import { reactive, ref } from "vue"
import Popup from "@/components/Popup.vue"
import { useDraftGuard } from "@/composables/useDraftGuard"
import type { PurseBalancesUpdateDto, PurseDto, PurseUpdateDto } from "@/types/DataTransferObjects"
import { currencyDenominations, type CurrencyDenomination } from "@/types/inventoryTypes"
import { displayedCurrencyDenominations } from "@/utils/inventory"

const props = defineProps<{ purse: PurseDto, saving: boolean, error: string }>()
const emit = defineEmits<{ save: [payload: PurseUpdateDto], cancel: [] }>()

type PurseAction = "deposit" | "withdraw"
const formError = ref("")
const purseChanges = reactive<Record<CurrencyDenomination, number>>({
  cp: 0,
  sp: 0,
  ep: 0,
  gp: 0,
  pp: 0,
})

const { canDiscard } = useDraftGuard(() => true, () => purseChanges, { saving: () => props.saving })

function updatePurse(action: PurseAction) {
  formError.value = ""
  const balances: PurseBalancesUpdateDto = {}

  for (const denomination of currencyDenominations) {
    const change = Number(purseChanges[denomination])
    if (!Number.isSafeInteger(change) || change < 0) {
      formError.value = "Use non-negative whole numbers for currency amounts."
      return
    }
    if (change === 0) continue

    const currentAmount = props.purse.balances[denomination]
    const resultingAmount =
      action === "deposit" ? currentAmount + change : currentAmount - change
    if (resultingAmount < 0) {
      formError.value = `You cannot withdraw more ${denomination} than the purse contains.`
      return
    }
    balances[denomination] = resultingAmount
  }

  if (Object.keys(balances).length === 0) {
    formError.value = "Enter at least one currency amount."
    return
  }

  emit("save", { balances })
}
</script>

<template>
  <Popup
    title="Adjust purse"
    @close="canDiscard() && emit('cancel')"
  >
    <form :inert="saving" class="purse-form" @submit.prevent="updatePurse('deposit')">
      <div class="purse-inputs">
        <label v-for="denomination in displayedCurrencyDenominations" :key="denomination">
          {{ denomination }}
          <input
            v-model.number="purseChanges[denomination]"
            type="number"
            min="0"
            step="1"
          />
          <small>
            Current: {{ purse.balances[denomination] }}
          </small>
        </label>
      </div>

      <p v-if="formError || error" class="form-error">{{ formError || error }}</p>
    </form>

    <template #footer>
      <button :disabled="saving" type="button" @click="updatePurse('deposit')">Deposit</button>
      <button :disabled="saving" type="button" class="danger" @click="updatePurse('withdraw')">Withdraw</button>
      <button :disabled="saving" type="button" class="secondary" @click="emit('cancel')">Cancel</button>
    </template>
  </Popup>
</template>

<style scoped>
.purse-form {
  display: grid;
  gap: 1rem;
}

.purse-inputs {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 0.5rem;
}

.purse-inputs label {
  text-align: center;
  text-transform: uppercase;
}

.purse-inputs input {
  padding-inline: 0.35rem;
  text-align: center;
}

.purse-inputs small {
  color: var(--color-text-muted);
  font-size: 0.7rem;
  text-transform: none;
}

@media (max-width: 520px) {
  .purse-inputs {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
