import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

const campaign = "The Shattered Coast and the Lost Kingdoms of the Northern Isles"

test.beforeEach(async ({ page }) => {
  await mockCampaign(page, "owner", campaign)
  await page.route("**/api/campaigns/1/sessions", route => route.fulfill({ json: [{
    id: 1, campaign_id: 1, title: "Arrival", date: "2026-01-01",
    revision: 1, description: "At the docks", tags: [],
  }] }))
  await page.route("**/api/campaigns/1/people", route => route.fulfill({ json: [] }))
  await page.goto("/sessions/1/notes")
  await expect(page.getByText("At the docks")).toBeVisible()
})

test("long campaign names leave the account and section tabs within reach", async ({ page }) => {
  for (const width of [1600, 1409, 1280, 1153, 1024, 673, 600, 450, 375, 320]) {
    await page.setViewportSize({ width, height: 760 })
    await expect(page.getByRole("link", { name: campaign })).toBeInViewport({ ratio: 1 })
    await expect(page.getByRole("button", { name: /Open account menu/ })).toBeInViewport({ ratio: 1 })
    await expect(page.getByRole("link", { name: "Rolls" })).toBeInViewport({ ratio: 1 })
    const size = await page.evaluate(() => ({
      overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
      height: document.querySelector("header")!.offsetHeight,
    }))
    expect(size.overflow, String(width)).toBeLessThanOrEqual(0)
    expect(size.height).toBeLessThan(110)
  }
})

test("mobile menu supports keyboard dismissal and navigation to every section", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 720 })
  const menu = page.getByRole("button", { name: "Menu", exact: true })
  await menu.click()
  await expect(page.getByRole("link", { name: "Sessions" })).toBeFocused()
  const links = page.locator("#campaign-links a")
  await expect(links).toHaveCount(6)
  for (const link of await links.all()) await expect(link).toBeInViewport({ ratio: 1 })
  await page.keyboard.press("Escape")
  await expect(menu).toBeFocused()
  await expect(links.first()).toBeHidden()
  await menu.click()
  await page.getByRole("link", { name: "People" }).click()
  await expect(page).toHaveURL(/\/people\?campaign=1$/)
  await expect(menu).toHaveAttribute("aria-expanded", "false")
})

test("mobile search and menus dismiss without losing the query", async ({ page }) => {
  await page.setViewportSize({ width: 450, height: 720 })
  const search = page.getByRole("button", { name: "Search campaign" })
  const input = page.getByRole("searchbox", { name: "Search phrase" })
  await search.click()
  await expect(input).toBeFocused()
  await input.fill("harbour")
  await page.getByRole("button", { name: /Open account menu/ }).click()
  await expect(input).toBeHidden()
  await page.keyboard.press("Escape")
  await search.click()
  await expect(input).toHaveValue("harbour")
  await page.route("**/api/campaigns/1/search", route => route.fulfill({ json: { query: "harbour", results: [] } }))
  await input.press("Enter")
  await expect(page).toHaveURL(/search\?q=harbour/)
  await expect(input).toBeHidden()
})

test("resizing to desktop restores inline links without reopening the mobile menu", async ({ page }) => {
  const menu = page.getByRole("button", { name: "Menu", exact: true })
  await page.setViewportSize({ width: 450, height: 720 })
  await menu.click()
  await page.setViewportSize({ width: 1280, height: 720 })
  await expect(menu).toBeHidden()
  await expect(page.locator("#campaign-links")).not.toHaveClass(/panel-open/)
  await expect(page.getByRole("link", { name: "Inventory" })).toBeInViewport()
  await expect(page.locator("#nav-banner-graphics")).toBeHidden()
  await page.setViewportSize({ width: 450, height: 720 })
  await expect(menu).toHaveAttribute("aria-expanded", "false")
})
