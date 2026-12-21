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
    await expect(page.getByText(/Everyone in the campaign can see this profile/)).toBeVisible()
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

for (const kind of ["notes", "backstory"]) {
  test(`${kind} explains sharing first and drops member grants when switched to private`, async ({ page }) => {
    await mockCampaign(page)
    await page.route("**/api/campaigns/1/characters/3", route => route.fulfill({ json: {
      person: { id: 3, name: "Nalia" },
    } }))
    await page.route("**/api/campaigns/1/members", route => route.fulfill({ json: [
      { username: "local", user_id: 1 }, { username: "friend", user_id: 2 },
    ] }))
    let failed = true
    await page.route(`**/api/campaigns/1/characters/3/${kind}`, route => {
      if (failed) {
        failed = false
        return route.fulfill({ status: 503, json: { detail: "Try later" } })
      }
      if (route.request().method() === "GET") return route.fulfill({ json: [] })
      const data = route.request().postDataJSON()
      return route.fulfill({ json: {
        ...data, id: 5, campaign_id: 1, tags: [], updated_at: "2026-01-10", can_write: true,
      } })
    })
    await page.goto(`/character/3/${kind}?campaign=1`)
    await expect(page.getByRole("alert")).toContainText("could not be loaded")
    await page.getByRole("button", { name: "Retry" }).click()
    await page.getByRole("button", { name: /^Add / }).click()
    const visibility = page.getByRole("combobox", { name: "Visibility" })
    await expect(visibility).toHaveValue("campaign")
    await expect(page.locator("main form select, main form textarea").first()).toHaveAccessibleName("Visibility")
    await visibility.selectOption("restricted")
    const access = page.getByLabel("Access for friend")
    await expect(access).toHaveValue("none")
    await access.selectOption("read")
    await visibility.selectOption("private")
    await expect(page.getByText(/Only the entry owner/)).toBeVisible()
    await page.getByLabel("Name", { exact: true }).fill("Private plan")
    await page.getByPlaceholder("Write here…").fill("Secret")
    const request = page.waitForRequest(r => r.method() === "POST")
    await page.getByRole("button", { name: "Save" }).click()
    expect((await request).postDataJSON()).toMatchObject({ visibility: "private", grants: [] })
    await expect(page.locator("article .visibility-badge")).toHaveText("Private")
    await page.getByRole("link", { name: "Coast" }).click()
    await expect(page.getByRole("heading", { name: "Campaign Dashboard" })).toBeVisible()
    expect(await page.evaluate(() => JSON.stringify(sessionStorage))).not.toContain("Private plan")
  })
}
