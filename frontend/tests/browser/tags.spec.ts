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
