import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

const people = [
  { id: 1, name: "Nalia", character_profile_available: true },
  { id: 2, name: "Fenn", character_profile_available: false },
].map(person => ({
  ...person, campaign_id: 1, revision: 3, role: "", description: "", tags: [],
}))

test.beforeEach(async ({ page }) => {
  await mockCampaign(page)
  await page.route("**/api/campaigns/1/people", route => route.fulfill({ json: people }))
})

test("deleting a character from People warns about linked records before sending a request", async ({ page }) => {
  let deletes = 0
  await page.route("**/api/campaigns/1/people/1?expected_revision=3", route => {
    deletes++
    return route.fulfill({ json: { deleted_id: 1 } })
  })
  await page.goto("/people/1")
  const button = page.getByRole("button", { name: "Delete" })
  await button.click()
  const dialog = page.getByRole("dialog", { name: "Delete entry?" })
  await expect(dialog).toContainText(/Nalia.*notes and backstory/)
  await expect(dialog.getByRole("button", { name: "Cancel" })).toBeFocused()
  await page.keyboard.press("Escape")
  await expect(button).toBeFocused()
  expect(deletes).toBe(0)
  await button.click()
  await dialog.getByRole("button", { name: "Delete entry" }).click()
  await expect(page).toHaveURL(/\/people\/2\?campaign=1$/)
  expect(deletes).toBe(1)
})

for (const kind of ["people", "locations", "factions"]) {
  test(`${kind} keeps the original draft when navigation or a save fails`, async ({ page }) => {
    const records = people.map(entry => ({ ...entry, type: "", members: [], people: [] }))
    await page.route(`**/api/campaigns/1/${kind}`, route => route.fulfill({ json: records }))
    await page.route(`**/api/campaigns/1/${kind}/1?expected_revision=3`, route =>
      route.fulfill({ status: 503, json: { detail: "Try later" } }),
    )
    await page.goto(`/${kind}/1`)
    await page.getByRole("button", { name: "Edit", exact: true }).click()
    const name = page.locator("main form input").first()
    await name.fill("Changed")
    await page.getByRole("button", { name: /Nalia/ }).click()
    page.once("dialog", dialog => dialog.dismiss())
    await page.getByRole("button", { name: /Fenn/ }).click()
    await expect(name).toHaveValue("Changed")
    await page.getByRole("button", { name: /Update/ }).click()
    await expect(page.getByRole("alert")).toBeVisible()
    await expect(name).toHaveValue("Changed")
    page.once("dialog", dialog => dialog.accept())
    await page.getByRole("button", { name: /Fenn/ }).click()
    await expect(page.locator("article h3")).toHaveText("Fenn")
  })
}

test("People retries a failed load without suggesting the list is empty", async ({ page }) => {
  await page.route("**/api/campaigns/1/people", route =>
    route.fulfill({ status: 503, json: { detail: "Unavailable" } }), { times: 1 })
  await page.goto("/people/1")
  await expect(page.getByRole("button", { name: "Add person" })).toBeDisabled()
  await page.getByRole("button", { name: "Retry" }).click()
  await expect(page.locator("article h3")).toHaveText("Nalia")
})

test("recent entries follow selection and forget deleted people", async ({ page }) => {
  await page.route("**/api/campaigns/1/people/1?expected_revision=3", route =>
    route.fulfill({ json: { deleted_id: 1 } }),
  )
  await page.goto("/people/1")
  await page.getByRole("button", { name: "Delete" }).click()
  await page.getByRole("dialog").getByRole("button", { name: "Delete entry" }).click()
  await expect(page).toHaveURL(/people\/2\?campaign=1$/)
  await page.getByRole("link", { name: "Coast" }).click()
  const recent = page.getByRole("navigation", { name: "Recently opened" })
  await expect(recent).toContainText("Fenn")
  await expect(recent).not.toContainText("Nalia")
})
