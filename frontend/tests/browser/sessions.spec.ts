import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

const first = {
  id: 1, title: "Arrival", date: "2026-01-01", revision: 3,
  campaign_id: 1, description: "At the docks", tags: [],
}
const second = { ...first, id: 2, title: "Departure", date: "2026-01-02", revision: 7 }

test.beforeEach(async ({ page }) => {
  await mockCampaign(page)
  await page.route("**/api/campaigns/1/**", async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    const fixtures = {
      "/api/campaigns/1/sessions": [first, second],
    }
    if (!(path in fixtures)) return route.fallback()
    await route.fulfill({ json: fixtures[path as keyof typeof fixtures] })
  })
})

test("the account menu closes on Escape and returns focus", async ({ page }) => {
  await page.goto("/sessions/2/notes")
  const menu = page.getByRole("button", { name: /Open account menu/ })
  await menu.click()
  await expect(page.getByRole("menuitem", { name: /Changelog/ })).toBeVisible()
  await page.keyboard.press("Escape")
  await expect(page.getByRole("menu")).toHaveCount(0)
  await expect(menu).toBeFocused()
})
