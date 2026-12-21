import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

test.beforeEach(async ({ page }) => {
  await mockCampaign(page)
  await page.route("**/api/campaigns", route => route.fulfill({ json: ["Coast", "Mountain"].map((name, i) => ({
    id: i + 1, name, membership_role: "owner", assigned_character_person_id: i === 1 ? 12 : null,
    capabilities: ["campaign.read", "shared_resource.write"], session_count: 1,
  })) }))
  for (const id of [1, 2]) {
    await page.route(`**/api/campaigns/${id}/sessions`, route => route.fulfill({ json: [{
      id: 7, campaign_id: id, title: "Quest " + id, revision: 1,
      date: "2026-01-01", description: "", tags: [],
    }] }))
  }
})

test("My character uses the dashboard button style and opens the assigned character", async ({ page }) => {
  await page.goto("/dashboard?campaign=2")
  const character = page.getByRole("link", { name: "My character" })
  await expect(character).toHaveClass(/button-link/)
  await character.click()
  await expect(page).toHaveURL(/character\/12\/overview\?campaign=2$/)
})

test("explicit campaign links override local selection and survive reload and copied links", async ({ page }) => {
  await page.goto("/sessions/7/notes?campaign=2")
  await expect(page.getByRole("heading", { name: "Quest 2" })).toBeVisible()
  await expect(page.getByRole("link", { name: "Rolls" })).toHaveAttribute("href", "/sessions/7/rolls?campaign=2")
  await expect(page.getByRole("link", { name: "People" })).toHaveAttribute("href", "/people?campaign=2")
  await page.reload()
  await expect(page.getByRole("heading", { name: "Quest 2" })).toBeVisible()
  await page.goto("/sessions/7/notes")
  await expect(page).toHaveURL(/notes\?campaign=2$/)
})

test("an unavailable or ambiguous campaign never opens another campaign's data", async ({ page }) => {
  const requests: string[] = []
  page.on("request", request => {
    if (request.url().endsWith("/sessions")) requests.push(request.url())
  })
  for (const query of ["campaign=999", "campaign=1&campaign=2", "campaign=abc"]) {
    await page.goto("/sessions/7/notes?" + query)
    await expect(page.getByText(/This campaign is unavailable/)).toBeVisible()
  }
  expect(requests).toEqual([])
})

test("campaign selection and browser history stay in sync", async ({ page }) => {
  await page.goto("/dashboard?campaign=1")
  await page.getByRole("button", { name: "Campaign list" }).click()
  await page.getByRole("listitem").filter({ hasText: "Mountain" }).getByRole("button", { name: "Select Campaign" }).click()
  await expect(page).toHaveURL(/dashboard\/campaign\?campaign=2$/)
  await expect(page.getByRole("heading", { name: "Mountain" })).toBeVisible()
  await page.goBack()
  await expect(page.getByRole("heading", { name: "Coast" })).toBeVisible()
})

test("dashboard resumes by played date and remembers the last session tab per campaign", async ({ page }) => {
  await page.route("**/api/campaigns/1/sessions", route => route.fulfill({ json: [
    { id: 8, campaign_id: 1, title: "Prologue", date: "2025-12-01", description: "", revision: 1, tags: [] },
    { id: 7, campaign_id: 1, title: "Arrival", date: "2026-01-01", description: "", revision: 1, tags: [] },
  ] }))
  await page.goto("/dashboard?campaign=1")
  await page.getByRole("link", { name: "Resume latest session" }).click()
  await expect(page).toHaveURL(/sessions\/7\/notes\?campaign=1$/)
  await page.getByRole("link", { name: "Rolls" }).click()
  await expect(page).toHaveURL(/sessions\/7\/rolls\?campaign=1$/)
  await page.getByRole("link", { name: "Coast" }).click()
  const recent = page.getByRole("navigation", { name: "Recently opened" })
  await expect(recent.getByRole("link")).toHaveCount(1)
  await expect(recent.getByRole("link")).toHaveAttribute("href", "/sessions/7/rolls?campaign=1")
  await page.reload()
  await expect(recent).toContainText("Arrival")
  await page.goto("/dashboard?campaign=2")
  await expect(recent).toHaveCount(0)
})

test("history is removed when campaign access is lost", async ({ page }) => {
  await page.goto("/sessions/7/notes?campaign=2")
  await expect(page.getByRole("heading", { name: "Quest 2" })).toBeVisible()
  await expect.poll(() => page.evaluate(() => JSON.stringify(sessionStorage))).toContain("Quest 2")
  await page.route("**/api/campaigns", route => route.fulfill({ json: [] }))
  await page.reload()
  await expect(page.getByText(/This campaign is unavailable/)).toBeVisible()
  expect(await page.evaluate(() => JSON.stringify(sessionStorage))).not.toContain("Quest 2")
})

test("cancelling Back while editing a campaign keeps the selected campaign and draft", async ({ page }) => {
  await page.goto("/dashboard?campaign=1")
  await page.getByRole("button", { name: "Campaign list" }).click()
  await page.getByRole("listitem").filter({ hasText: "Mountain" }).getByRole("button", { name: "Select Campaign" }).click()
  await expect(page).toHaveURL(/campaign=2$/)
  await page.getByRole("button", { name: "Start new campaign" }).click()
  const name = page.getByLabel("Campaign name")
  await name.fill("New world")
  page.once("dialog", dialog => dialog.dismiss())
  await page.goBack()
  await expect(page).toHaveURL(/campaign=2$/)
  await expect(name).toHaveValue("New world")
  await expect(page.getByRole("link", { name: "Mountain" })).toBeVisible()
})
