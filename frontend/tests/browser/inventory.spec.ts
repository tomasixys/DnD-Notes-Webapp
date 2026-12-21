import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

const items = [
  { id: 1, name: "Torch", category: "equipment", rarity: "common" },
  { id: 2, name: "Amulet", category: "valuable", rarity: null },
].map(item => ({ ...item, description: "", quantity: 1, unit_value: null, total_value: null }))

const inventory = {
  id: 7, campaign_id: 1, revision: 3, name: "Pack", members: [], items,
  purse: {
    balances: { gp: 5, sp: 0, cp: 0, pp: 0, ep: 0 },
    total_value: { amount: "5", denomination: "gp" },
  },
}

test.beforeEach(async ({ page }) => {
  await mockCampaign(page)
  await page.route("**/api/campaigns/1/inventory", route => route.fulfill({ json: inventory }))
})

test("inventory filters and sorts without losing an item draft", async ({ page }) => {
  await page.goto("/inventory/1")
  const rows = page.locator(".inventory-list-item")
  await expect(rows.first()).toContainText("Torch")
  await page.getByLabel("Sort inventory").selectOption("name_asc")
  await expect(rows.first()).toContainText("Amulet")
  await page.getByLabel("Filter by category").selectOption("valuable")
  await expect(rows).toHaveCount(1)
  await page.getByLabel("Search inventory").fill("torch")
  await expect(rows).toHaveCount(0)
  await page.getByLabel("Search inventory").clear()
  await page.getByRole("button", { name: "Edit", exact: true }).click()
  const name = page.locator(".item-form").getByLabel("Name")
  await name.fill("Lantern")
  const dialog = page.waitForEvent("dialog")
  const click = rows.first().click()
  await (await dialog).dismiss()
  await click
  await expect(name).toHaveValue("Lantern")
  await expect(page).toHaveURL(/inventory\/1\?campaign=1$/)
})

test("item and purse updates use successive revisions and reject invalid transfers", async ({ page }) => {
  const updated = { ...inventory, revision: 4, items: [{ ...items[0], name: "Lantern" }, items[1]] }
  await page.route("**/inventory/items/1?expected_revision=3", route => {
    expect(route.request().method()).toBe("PATCH")
    expect(route.request().postDataJSON().name).toBe("Lantern")
    return route.fulfill({ json: updated })
  })
  const writes: unknown[] = []
  await page.route("**/inventory/purse?expected_revision=4", route => {
    writes.push(route.request().postDataJSON())
    return route.fulfill({ json: { ...updated, revision: 5 } })
  })
  await page.goto("/inventory/1")
  await page.getByRole("button", { name: "Edit", exact: true }).click()
  await page.locator(".item-form").getByLabel("Name").fill("Lantern")
  await page.getByRole("button", { name: "Save changes" }).click()
  await expect(page.getByRole("heading", { name: "Lantern" })).toBeVisible()
  await page.getByRole("button", { name: "Manage purse" }).click()
  const coins = page.locator(".purse-form")
  const gold = coins.getByLabel(/gp/)
  await gold.fill("6")
  const withdraw = page.getByRole("button", { name: "Withdraw" })
  await withdraw.click()
  await expect(coins).toContainText("cannot withdraw more gp")
  await gold.fill("2")
  await coins.getByLabel(/sp/).fill("-1")
  await withdraw.click()
  await expect(coins).toContainText("whole numbers")
  expect(writes).toEqual([])
  await coins.getByLabel(/sp/).fill("0")
  await withdraw.click()
  await expect(coins).toBeHidden()
  expect(writes).toEqual([{ balances: { gp: 3 } }])
})

test("creating an item opens the saved record without a discard prompt", async ({ page }) => {
  await page.route("**/inventory/items?expected_revision=3", route => {
    const created = { ...items[0], ...route.request().postDataJSON(), id: 3 }
    return route.fulfill({ json: { ...inventory, revision: 4, items: [...items, created] } })
  })
  await page.goto("/inventory/1")
  await page.getByRole("button", { name: "Add item" }).click()
  const form = page.locator(".item-form")
  await form.getByLabel("Name").fill("Rope")
  await form.getByRole("button", { name: "Add item" }).click()
  await expect(page).toHaveURL(/inventory\/3\?campaign=1$/)
  await expect(page.getByRole("heading", { name: "Rope" })).toBeVisible()
})

test("the purse dialog focuses the first coin and preserves changes on cancelled Escape", async ({ page }) => {
  await page.goto("/inventory/1")
  const trigger = page.getByRole("button", { name: "Manage purse" })
  await trigger.click()
  const dialog = page.getByRole("dialog", { name: "Adjust purse" })
  const coin = dialog.getByRole("spinbutton").first()
  await expect(coin).toBeFocused()
  await coin.fill("2")
  page.once("dialog", prompt => prompt.dismiss())
  await page.keyboard.press("Escape")
  await expect(coin).toHaveValue("2")
  page.once("dialog", prompt => prompt.accept())
  await page.keyboard.press("Escape")
  await expect(dialog).toBeHidden()
  await expect(trigger).toBeFocused()
})

test("global search includes inventory and opens the matching item", async ({ page }) => {
  await page.route("**/api/campaigns/1/search", route => {
    expect(route.request().postDataJSON().resource_types).toContain("inventory_item")
    return route.fulfill({ json: { results: [{
      campaign_id: 1, resource_type: "inventory_item", resource_id: 2,
      title: "Amulet", context: "Valuable · ×1", snippet: "A silver charm", relevance: 1,
    }] } })
  })
  await page.goto("/search?q=amulet&campaign=1")
  await expect(page.getByRole("checkbox", { name: "Inventory" })).toBeChecked()
  await page.getByRole("link", { name: /Amulet/ }).click()
  await expect(page).toHaveURL(/inventory\/2\?campaign=1$/)
  await expect(page.getByRole("heading", { name: "Amulet" })).toBeVisible()
})
