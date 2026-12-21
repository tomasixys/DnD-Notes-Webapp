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
  let message = ""
  page.once("dialog", dialog => {
    message = dialog.message()
    return dialog.dismiss()
  })
  await button.click()
  expect(message).toMatch(/Nalia.*notes and backstory/)
  expect(deletes).toBe(0)
  page.once("dialog", dialog => dialog.accept())
  await button.click()
  await expect(page).toHaveURL(/\/people\/2$/)
  expect(deletes).toBe(1)
})
