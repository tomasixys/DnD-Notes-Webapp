import { currencyDenominations, type CurrencyDenomination, type ItemRarity } from "@/types/inventoryTypes"

export const displayedCurrencyDenominations: CurrencyDenomination[] = [
  ...currencyDenominations,
].reverse()

export function moneyValue(money: { amount: string } | null | undefined): number {
  if (!money) return 0
  const amount = Number(money.amount)
  return Number.isFinite(amount) ? amount : 0
}

export function formatGold(amount: number): string {
  return `${amount.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} gp`
}

export function displayName(value: string): string {
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function rarityClass(rarity: ItemRarity | null): string | null {
  return rarity ? `rarity-${rarity.replace(/_/g, "-")}` : null
}
