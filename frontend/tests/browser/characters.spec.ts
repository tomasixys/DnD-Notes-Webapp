import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

for (const role of ["owner", "member"] as const) {
  test(`character creation only loads existing people with permission (${role})`, async ({ page }) => {
    await mockCampaign(page, role)
    await page.route("**/api/campaigns/1/characters/active", route =>
      route.fulfill({ contentType: "application/json", body: "null" }),
    )
    let requests = 0
    await page.route("**/api/campaigns/1/people", route => {
      requests++
      return route.fulfill({ json: [{ id: 3, name: "Nalia", character_profile_available: false }] })
    })
    await page.goto("/character/overview")
    await page.getByRole("button", { name: "Create character" }).click()
    await expect(page.getByLabel("Name", { exact: true })).toBeVisible()
    const select = page.getByRole("combobox", { name: /People entry/ })
    if (role === "owner") {
      await select.selectOption({ label: "Use Nalia" })
      await expect(page.getByLabel("Name", { exact: true })).toHaveCount(0)
      expect(requests).toBe(1)
    } else {
      await expect(select).toHaveCount(0)
      expect(requests).toBe(0)
    }
  })
}
