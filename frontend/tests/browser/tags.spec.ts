import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

const person = {
  id: 1, campaign_id: 1, revision: 2, name: "Nalia", role: "Scout",
  description: "", tags: [], character_profile_available: false,
}
const suggestions = [
  { reference_type: "location", reference_id: 2, label: "Port Rime" },
  { reference_type: "location", reference_id: 3, label: "Docks" },
  { reference_type: "faction", reference_id: 4, label: "Port Watch" },
  { reference_type: "person", reference_id: 1, label: "Nalia" },
  { reference_type: "session", reference_id: null, label: "Arrival", ambiguous: true },
  { reference_type: null, reference_id: null, label: "ally" },
]

test.beforeEach(async ({ page }) => {
  await mockCampaign(page)
  await page.route("**/api/campaigns/1/people", route => route.fulfill({ json: [person] }))
  await page.route("**/api/campaigns/1/tags/suggestions", route => route.fulfill({ json: suggestions }))
})

test("keyboard and pointer selections preserve surrounding tags and save typed links", async ({ page }) => {
  const requests: string[] = []
  page.on("request", request => {
    if (request.url().endsWith("/tags/suggestions")) requests.push(request.url())
  })
  await page.route("**/api/campaigns/1/people/1?expected_revision=2", route => route.fulfill({ json: person }))
  await page.goto("/people/1")
  await page.getByRole("button", { name: "Edit", exact: true }).click()
  const location = page.getByRole("combobox", { name: "Location" })
  await location.fill("port")
  await expect(page.getByRole("option")).toHaveCount(1)
  await page.getByRole("option", { name: /Port Rime/ }).click()
  await expect(location).toHaveValue("Port Rime")
  const tags = page.getByRole("combobox", { name: "Tags" })
  await tags.fill("ally, fa, quest")
  await tags.press("Home")
  for (let i = 0; i < 8; i++) await tags.press("ArrowRight")
  await expect(page.getByRole("option", { name: /Port Watch/ })).toBeVisible()
  await tags.press("ArrowDown")
  await tags.press("Enter")
  await expect(tags).toHaveValue("ally, faction:Port Watch, quest")
  await tags.press("End")
  await tags.pressSequentially(", location:port")
  await page.getByRole("option", { name: /Port Rime/ }).click()
  await tags.pressSequentially(", ")
  await expect(page.getByRole("option", { name: /Port Rime|ally/ })).toHaveCount(0)
  await tags.press("Escape")
  await expect(tags).toBeFocused()
  await expect(tags).toHaveAttribute("aria-expanded", "false")
  const request = page.waitForRequest(r => r.method() === "PUT")
  await page.getByRole("button", { name: "Update person" }).click()
  expect((await request).postDataJSON()).toMatchObject({
    location: "Port Rime", tags: ["ally", "faction:Port Watch", "quest", "location:Port Rime"],
  })
  expect(requests).toHaveLength(1)
})

test("a parent cannot suggest itself and duplicate titles do not promise a unique link", async ({ page }) => {
  await page.route("**/api/campaigns/1/locations", route => route.fulfill({ json: [
    { ...person, id: 2, name: "Port Rime", people: [], type: "Town" },
  ] }))
  await page.goto("/locations/2")
  await page.getByRole("button", { name: "Edit", exact: true }).click()
  await page.getByRole("combobox", { name: "Parent location" }).focus()
  await expect(page.getByRole("option")).toHaveCount(1)
  await expect(page.getByRole("option")).toContainText("Docks")
  const tags = page.getByRole("combobox", { name: "Tags" })
  await tags.fill("Arrival")
  await expect(page.getByRole("option", { name: /Multiple matches/ })).toHaveAttribute("aria-disabled", "true")
  await tags.press("ArrowDown")
  await tags.press("Enter")
  await expect(tags).toHaveValue("Arrival")
})

test("suggestion failures preserve free text and retry on refocus", async ({ page }) => {
  await page.route("**/api/campaigns/1/tags/suggestions", route =>
    route.fulfill({ status: 503, json: { detail: "Busy" } }), { times: 1 })
  await page.goto("/people/1")
  await page.getByRole("button", { name: "Edit", exact: true }).click()
  const tags = page.getByRole("combobox", { name: "Tags" })
  await tags.focus()
  await expect(page.getByText(/Suggestions unavailable/)).toBeVisible()
  await tags.fill("custom, al")
  await expect(page.getByText(/Suggestions unavailable/)).toBeVisible()
  await tags.blur()
  await tags.focus()
  await page.getByRole("option", { name: /ally/ }).click()
  await expect(tags).toHaveValue("custom, ally")
})

test("Referenced by loads on demand, retries, and follows a note to the right character", async ({ page }) => {
  let requests = 0
  await page.route("**/api/campaigns/1/tags/person/1/links", route => {
    requests++
    if (requests === 1) return route.fulfill({ status: 503, json: { detail: "Busy" } })
    return route.fulfill({ json: { parent_id: null, incoming: [
      { resource_type: "session", resource_id: 12, parent_id: null, label: "Rescue", relationship: "associated_with" },
      { resource_type: "backstory_note", resource_id: 7, parent_id: 4, label: "Origins", relationship: "associated_with" },
    ] } })
  })
  await page.route("**/api/campaigns/1/characters/4", route => route.fulfill({ json: { person: { id: 4 } } }))
  await page.route("**/api/campaigns/1/characters/4/backstory", route => route.fulfill({ json: [
    { id: 7, title: "Origins", content: "Rescued by Nalia", visibility: "campaign", tags: [], updated_at: "2026-01-01" },
  ] }))
  await page.goto("/people/1")
  const summary = page.getByText("Referenced by")
  await expect(summary).toBeVisible()
  expect(requests).toBe(0)
  await summary.click()
  await page.getByRole("button", { name: "Retry" }).click()
  await expect(page.getByRole("link", { name: /Rescue/ })).toHaveAttribute("href", "/sessions/12/notes?campaign=1")
  await page.getByRole("link", { name: /Origins/ }).click()
  await expect(page).toHaveURL(/character\/4\/backstory\/7\?campaign=1$/)
  await expect(page.getByText("Rescued by Nalia")).toBeVisible()
})

test("resolved character tags navigate and invalid references show their status", async ({ page }) => {
  await page.route("**/api/campaigns/1/people", route => route.fulfill({ json: [{
    ...person, tags: [
      { label: "Plans", reference_type: "character_note", reference_id: 5, resolution_state: "resolved" },
      { label: "Old city", reference_type: "location", reference_id: null, resolution_state: "unresolved" },
      { label: "Arrival", reference_type: "session", reference_id: null, resolution_state: "ambiguous" },
    ].map(tag => ({ ...tag, value: tag.reference_type + ":" + tag.label, relationship_type: "associated_with" })),
  }] }))
  await page.route("**/api/campaigns/1/tags/character_note/5/links", route =>
    route.fulfill({ json: { parent_id: 4, incoming: [] } }))
  await page.goto("/people/1")
  await expect(page.getByText("No match", { exact: true })).toBeVisible()
  await expect(page.getByText("Multiple matches", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: /Open Character note: Plans/ }).click()
  await expect(page).toHaveURL(/character\/4\/notes\/5\?campaign=1$/)
})

test.describe("touch navigation", () => {
  test.use({ hasTouch: true, viewport: { width: 360, height: 560 } })

  test("phone users can scroll suggestions and tap a typed link", async ({ page }) => {
    await page.route("**/api/campaigns/1/tags/suggestions", route => route.fulfill({ json:
      Array.from({ length: 10 }, (_, i) => ({
        label: "Harbour district " + i, reference_id: i + 1, reference_type: "location", ambiguous: false,
      })),
    }))
    await page.goto("/people/1")
    await page.getByRole("button", { name: "Edit", exact: true }).click()
    const tags = page.getByRole("combobox", { name: "Tags" })
    await tags.scrollIntoViewIfNeeded()
    await tags.fill("harb")
    const list = page.getByRole("listbox")
    await expect(list).toBeInViewport()
    await page.setViewportSize({ width: 360, height: 360 })
    await tags.scrollIntoViewIfNeeded()
    await expect(list).toBeInViewport()
    await expect.poll(() => list.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true)
    await page.getByRole("option").last().tap()
    await expect(tags).toHaveValue("location:Harbour district 7")
    await expect(list).toBeHidden()
  })
})
