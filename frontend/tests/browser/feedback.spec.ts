import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

test("search distinguishes request failures from no matches and retries the same filters", async ({ page }) => {
  await mockCampaign(page)
  const queries: unknown[] = []
  await page.route("**/api/campaigns/1/search", route => {
    queries.push(route.request().postDataJSON())
    if (queries.length === 1) return route.fulfill({ status: 503, json: { detail: "Try later" } })
    return route.fulfill({ json: { query: "docks", results: [] } })
  })
  await page.goto("/search?q=docks&types=person&campaign=1")
  await expect(page.getByRole("alert")).toContainText("Search could not load")
  await expect(page.getByText("No matching entries were found.")).toBeHidden()
  await page.getByRole("button", { name: "Retry" }).click()
  await expect(page.getByText("No matching entries were found.")).toBeVisible()
  expect(queries).toEqual(Array(2).fill({ query: "docks", resource_types: ["person"] }))
})

test("backup progress remains visible until the download is ready", async ({ page }) => {
  await mockCampaign(page)
  await page.route("**/api/campaigns", route => route.fulfill({ json: [{
    id: 1, name: "Coast", membership_role: "owner", capabilities: ["campaign.read", "campaign.export"],
  }] }))
  let release!: () => void
  const ready = new Promise<void>(resolve => { release = resolve })
  await page.route("**/api/campaigns/1/backup/export", async route => {
    await ready
    return route.fulfill({
      body: "test",
      contentType: "application/octet-stream",
      headers: {
        "Access-Control-Expose-Headers": "Content-Disposition",
        "Content-Disposition": "attachment; filename=Coast.backup",
      },
    })
  })
  await page.goto("/dashboard")
  await page.getByRole("button", { name: "Campaign list" }).click()
  await page.getByRole("button", { name: "Export" }).click()
  await expect(page.getByRole("progressbar", { name: "Exporting backup…" })).toBeVisible()
  const download = page.waitForEvent("download")
  release()
  expect((await download).suggestedFilename()).toBe("Coast.backup")
  await expect(page.getByRole("progressbar")).toHaveCount(0)
  await expect(page.getByText("Backup download started.")).toBeVisible()
})
