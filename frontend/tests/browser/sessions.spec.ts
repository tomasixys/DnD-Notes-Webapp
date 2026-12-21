import { expect, test, type Page } from "@playwright/test"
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
      "/api/campaigns/1/rolls/campaign-stats": { num_rolls: 0, roll_avg: 0, roll_luck: 0 },
      "/api/campaigns/1/rolls/sessions/2": {
        session_id: 2, revision: 4, rolls: [], average: 0, roll_luck: 0, other_contributors: [],
      },
    }
    if (path === "/api/campaigns/1/sessions/2" && request.method() === "PUT") {
      return route.fulfill({ json: { ...second, ...request.postDataJSON(), revision: 8 } })
    }
    const addRoll = path === "/api/campaigns/1/rolls" && request.method() === "POST"
    const clear = path === "/api/campaigns/1/rolls/sessions/2" && request.method() === "DELETE"
    if (addRoll || clear) {
      return route.fulfill({ json: {
        campaign_stats: fixtures["/api/campaigns/1/rolls/campaign-stats"],
        session_stats: {
          ...fixtures["/api/campaigns/1/rolls/sessions/2"],
          revision: addRoll ? 5 : 6,
          rolls: addRoll ? [request.postDataJSON().roll] : [],
        },
      } })
    }
    if (!(path in fixtures)) return route.fallback()
    await route.fulfill({ json: fixtures[path as keyof typeof fixtures] })
  })
})

async function editSecond(page: Page) {
  await page.goto("/sessions/1/notes")
  await page.getByRole("button", { name: /Departure/ }).click()
  await page.getByRole("button", { name: "Edit" }).click()
  await page.locator("main textarea").fill("New departure notes")
}

test("cancelling Back keeps the draft and its original save target", async ({ page }) => {
  await editSecond(page)
  const dialog = page.waitForEvent("dialog", { timeout: 3000 })
  await page.evaluate(() => history.back())
  await (await dialog).dismiss()
  await expect(page).toHaveURL(/\/sessions\/2\/notes\?campaign=1$/)
  await expect(page.locator("main textarea")).toHaveValue("New departure notes")
  const save = page.waitForRequest(request => request.method() === "PUT")
  await page.getByRole("button", { name: "Update session" }).click()
  const request = await save
  expect(request.url()).toMatch(/\/sessions\/2\?expected_revision=7$/)
  await expect(page.locator("article")).toContainText("New departure notes")
})

test("accepting Back clears the old form before viewing another session", async ({ page }) => {
  await editSecond(page)
  page.once("dialog", dialog => dialog.accept())
  await page.goBack()
  await expect(page.locator("article h3")).toHaveText("Arrival")
  await expect(page.locator("main textarea")).toHaveCount(0)
  await page.goForward()
  await expect(page.locator("article h3")).toHaveText("Departure")
})

test("switching between Rolls and Notes keeps the current draft", async ({ page }) => {
  await editSecond(page)
  await page.getByRole("link", { name: "Rolls" }).click()
  await expect(page.getByRole("button", { name: "Add roll" })).toBeVisible()
  await page.getByRole("link", { name: "Notes", exact: true }).click()
  await expect(page.locator("main textarea")).toHaveValue("New departure notes")
})

test("clicking Sessions again selects a real entry", async ({ page }) => {
  await page.goto("/sessions/2/notes")
  await expect(page.locator("article h3")).toHaveText("Departure")
  await page.getByRole("link", { name: "Sessions", exact: true }).click()
  await expect(page.locator("article h3")).toHaveText("Departure")
  await expect(page).toHaveURL(/\/sessions\/2\/notes\?campaign=1$/)
})

test("adding and clearing rolls leaves the note revision alone", async ({ page }) => {
  await page.goto("/sessions/2/rolls")
  await page.getByLabel("Add d20 roll").fill("18")
  const add = page.waitForRequest(request => request.method() === "POST")
  await page.getByRole("button", { name: "Add roll" }).click()
  expect((await add).url()).toMatch(/\/rolls\?expected_roll_revision=4$/)
  await expect(page.locator(".roll-pill")).toHaveText("18")

  const clear = page.waitForRequest(request => request.method() === "DELETE")
  await page.getByRole("button", { name: "Delete your rolls" }).click()
  await page.getByRole("dialog").getByRole("button", { name: "Delete rolls" }).click()
  expect((await clear).url()).toMatch(/\/rolls\/sessions\/2\?expected_roll_revision=5$/)
  await expect(page.locator(".roll-pill")).toHaveCount(0)

  await page.getByRole("link", { name: "Notes", exact: true }).click()
  await page.getByRole("button", { name: "Edit" }).click()
  await page.locator("main textarea").fill("Everyone made it")
  const save = page.waitForRequest(request => request.method() === "PUT")
  await page.getByRole("button", { name: "Update session" }).click()
  expect((await save).url()).toMatch(/\/sessions\/2\?expected_revision=7$/)
})

test("a failed request and a missing session are distinct from an empty list", async ({ page }) => {
  await page.route("**/api/campaigns/1/sessions", route => route.fulfill({
    status: 503, json: { detail: "Unavailable" },
  }), { times: 1 })
  await page.goto("/sessions/99/notes")
  await expect(page.getByRole("alert")).toContainText("Could not load sessions")
  await page.getByRole("button", { name: "Retry" }).click()
  await expect(page.getByRole("alert")).toContainText("unavailable in the selected campaign")
  await expect(page.getByRole("button", { name: "Add session" })).toHaveCount(0)
  await page.getByRole("button", { name: /Arrival/ }).click()
  await expect(page.locator("article h3")).toHaveText("Arrival")
})

test("a draft survives reselecting its row and declining navigation to Search", async ({ page }) => {
  await editSecond(page)
  await page.getByRole("button", { name: /Departure/ }).click()
  await expect(page.locator("main textarea")).toHaveValue("New departure notes")
  await page.getByRole("searchbox").fill("docks")
  page.once("dialog", dialog => dialog.dismiss())
  await page.getByRole("button", { name: "Search" }).click()
  await expect(page.locator("main textarea")).toHaveValue("New departure notes")
  page.once("dialog", dialog => dialog.accept())
  await page.getByRole("button", { name: /Arrival/ }).click()
  await expect(page.locator("article h3")).toHaveText("Arrival")
})

test("reloading a dirty draft triggers a browser warning", async ({ page }) => {
  await editSecond(page)
  const warning = page.waitForEvent("dialog", { timeout: 3000 })
  await page.evaluate(() => { setTimeout(() => location.reload(), 0) })
  const dialog = await warning
  expect(dialog.type()).toBe("beforeunload")
  await dialog.dismiss()
  await expect(page.locator("main textarea")).toHaveValue("New departure notes")
})

test("a failed save keeps the draft and permits retrying the original revision", async ({ page }) => {
  await editSecond(page)
  await page.route("**/api/campaigns/1/sessions/2?expected_revision=7", route => route.fulfill({
    status: 503, json: { detail: "Unavailable" },
  }), { times: 1 })
  const submit = page.getByRole("button", { name: "Update session" })
  await submit.click()
  await expect(page.locator(".form-error")).toContainText("could not be saved")
  await expect(page.locator("main textarea")).toHaveValue("New departure notes")
  await submit.click()
  await expect(page.locator("article")).toContainText("New departure notes")
})

test("the first session opens after saving and the last deletion returns to the empty list", async ({ page }) => {
  await page.route("**/api/campaigns/1/sessions", route => route.fulfill({
    json: route.request().method() === "POST" ? first : [],
  }))
  await page.route("**/api/campaigns/1/sessions/1?expected_revision=3", route =>
    route.fulfill({ json: { deleted_id: 1 } }),
  )
  await page.goto("/sessions/notes")
  await page.getByRole("button", { name: "Add session" }).click()
  await page.getByPlaceholder("Session title").fill("Arrival")
  await page.getByRole("button", { name: "Save session" }).click()
  await expect(page).toHaveURL(/\/sessions\/1\/notes\?campaign=1$/)
  await expect(page.locator("article h3")).toHaveText("Arrival")
  await page.getByRole("button", { name: "Delete" }).click()
  await page.getByRole("dialog").getByRole("button", { name: "Cancel" }).click()
  await expect(page.locator("article h3")).toHaveText("Arrival")
  await page.getByRole("button", { name: "Delete" }).click()
  await page.getByRole("dialog").getByRole("button", { name: "Delete session" }).click()
  await expect(page).toHaveURL(/\/sessions\/notes\?campaign=1$/)
  await expect(page.locator("article h3")).toHaveText("Add the first session")
})

test("a remote edit preserves the hidden draft and a failed refresh keeps it open", async ({ page }) => {
  await editSecond(page)
  await page.getByRole("link", { name: "Rolls" }).click()
  await expect(page.getByLabel("Add d20 roll")).toBeVisible()

  await page.route("**/api/campaigns/1/changes*", route => route.fulfill({ json: {
    cursor: 1, changes: [{
      sequence: 1, resource_type: "session", resource_id: 2, action: "updated", revision: 8,
    }],
  } }))
  await page.evaluate(() => window.dispatchEvent(new Event("focus")))
  await expect(page.locator(".concurrency-notice")).toContainText("another client")

  await page.context().grantPermissions(["clipboard-read", "clipboard-write"])
  await page.getByRole("button", { name: "Copy draft" }).click()
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText()))
    .toContain("New departure notes")

  await page.route("**/api/campaigns", route => route.fulfill({
    status: 503, json: { detail: "Unavailable" },
  }), { times: 1 })
  await page.getByRole("button", { name: "Refresh view" }).click()
  await expect(page.getByRole("alert")).toContainText("Refresh failed")
  await page.getByRole("link", { name: "Notes", exact: true }).click()
  await expect(page.locator("main textarea")).toHaveValue("New departure notes")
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

test("mobile session picker follows the route and respects unsaved notes", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 700 })
  await page.goto("/sessions/2/notes")
  const picker = page.getByRole("combobox", { name: "Select session" })
  await expect(picker).toHaveValue("2")
  await expect(page.getByText("Session list")).toBeHidden()
  await expect(page.getByText("At the docks")).toBeInViewport()
  await page.getByRole("button", { name: "Edit" }).click()
  const notes = page.locator("main textarea")
  await notes.fill("Unfinished notes")
  page.once("dialog", dialog => dialog.dismiss())
  await picker.selectOption("1")
  await expect(picker).toHaveValue("2")
  await expect(notes).toHaveValue("Unfinished notes")
  page.once("dialog", dialog => dialog.accept())
  await picker.selectOption("1")
  await expect(page).toHaveURL(/sessions\/1\/notes\?campaign=1$/)
  await expect(picker).toHaveValue("1")
  await page.goBack()
  await expect(picker).toHaveValue("2")
  await page.getByRole("link", { name: "Rolls" }).click()
  await expect(page).toHaveURL(/sessions\/2\/rolls\?campaign=1$/)
  await expect(picker).toHaveValue("2")
})

test("delete last roll shows the value and refreshes both totals", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 })
  const stats = { session_id: 2, revision: 4, rolls: [8, 12], average: 10, roll_luck: 0.4, other_contributors: [] }
  await page.route("**/rolls/sessions/2", route => route.fulfill({ json: stats }))
  await page.route("**/rolls/sessions/2/last?expected_roll_revision=4", route => {
    expect(route.request().method()).toBe("DELETE")
    return route.fulfill({ json: {
      session_stats: { ...stats, revision: 5, rolls: [8], average: 8 },
      campaign_stats: { num_rolls: 3, roll_avg: 9, roll_luck: 0.3 },
    } })
  })
  await page.goto("/sessions/2/rolls")
  await page.getByRole("button", { name: "Delete last roll (12)" }).click()
  await expect(page.locator(".roll-pill")).toHaveText(["8"])
  await expect(page.getByRole("button", { name: "Delete last roll (8)" })).toBeVisible()
  await expect(page.getByText("Total rolls").locator("+ dd")).toHaveText("3")
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
})
