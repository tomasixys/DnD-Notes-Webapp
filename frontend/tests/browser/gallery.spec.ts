import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

const entry = {
  url: "campaigns/1/gallery/abc", caption: "Harbour", source: "Arrival",
  parent_type: "session", parent_id: 4, character: false, can_delete: true,
}
const character = {
  ...entry, url: "campaigns/1/gallery/def", caption: "Portrait", source: "Nalia",
  parent_type: "person", parent_id: 7, character: true, can_delete: false,
}
const png = "public/icons8-dungeons-and-dragons-color-32.png"

test.beforeEach(async ({ page }) => {
  await mockCampaign(page)
  await page.route("**/api/campaigns/1/gallery", route => route.fulfill({
    json: { can_upload: false, images: [entry, character] },
  }))
  await page.route(/gallery\/(abc|def)(\?.*)?$/, route => {
    if (route.request().method() === "DELETE") return route.fulfill({ json: { deleted_id: "abc" } })
    return route.fulfill({ contentType: "image/png", path: png })
  })
})

test("campaign gallery uses thumbnails until opened and links to the source", async ({ page }) => {
  const originals: string[] = []
  page.on("request", request => {
    if (/gallery\/(abc|def)$/.test(request.url())) originals.push(request.url())
  })
  await page.goto("/gallery?campaign=1")
  const cards = page.locator(".image-card")
  await expect(cards).toHaveCount(2)
  await expect(cards.first().locator("img")).toHaveAttribute("src", /abc\?thumbnail=true$/)
  expect(originals).toEqual([])
  await cards.first().click()
  const viewer = page.getByRole("dialog")
  await expect(viewer.locator("img")).toHaveAttribute("src", /gallery\/abc$/)
  await expect(viewer.getByRole("link")).toHaveAttribute("href", "/sessions/4/notes?campaign=1")
  await viewer.getByText("Next").click()
  await expect(viewer.getByRole("link")).toHaveAttribute("href", "/character/7/images?campaign=1")
  await expect(viewer.getByText("Delete image")).toHaveCount(0)
  await page.keyboard.press("Escape")
  await expect(cards.first()).toBeFocused()
  await page.getByLabel("Filter images by source").selectOption("Character")
  await expect(cards).toHaveCount(1)
})

test("character images display originals and respect read-only permissions", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 })
  await page.route("**/api/campaigns/1/characters/7", route => route.fulfill({ json: {
    person: { id: 7, name: "Nalia" },
  } }))
  await page.route("**/gallery/person/7", route => route.fulfill({ json: {
    can_upload: false, images: [character],
  } }))
  await page.goto("/character/7/images?campaign=1")
  await expect(page.getByRole("link", { name: "Images", exact: true })).toHaveAttribute("href", "/character/7/images?campaign=1")
  await expect(page.locator(".large .image-card img")).toHaveAttribute("src", /gallery\/def$/)
  await expect(page.getByText("Add image")).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
})

test("session images support preview, upload and confirmed deletion", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 })
  await page.route("**/api/campaigns/1/sessions", route => route.fulfill({ json: [{
    id: 4, campaign_id: 1, title: "Arrival", date: "2026-01-01", revision: 1, tags: [],
  }] }))
  await page.route("**/gallery/session/4", route => {
    const upload = route.request().method() === "POST"
    if (upload) expect(route.request().postData()).toContain("Harbour")
    return route.fulfill({ json: { can_upload: true, images: upload ? [entry] : [] } })
  })
  await page.goto("/sessions/4/notes?campaign=1")
  await page.getByRole("button", { name: "Add image" }).click()
  await page.getByLabel("Image file").setInputFiles(png)
  await expect(page.getByAltText("Upload preview")).toBeVisible()
  await page.getByLabel("Caption").fill("Harbour")
  await page.getByRole("button", { name: "Upload image" }).click()
  await page.locator(".image-card").click()
  await page.getByRole("button", { name: "Delete image" }).click()
  await page.getByRole("dialog", { name: "Delete image?" }).getByText("Delete image", { exact: true }).click()
  await expect(page.locator(".image-card")).toHaveCount(0)
  await expect(page.getByText("Image deleted.")).toBeVisible()
})

test("the campaign cover opens at actual size and restores focus on close", async ({ page }) => {
  await page.route("**/api/campaigns", route => route.fulfill({ json: [{
    id: 1, name: "Coast", capabilities: [], membership_role: "viewer", session_count: 0,
    image_url: "campaigns/1/assets/image",
  }] }))
  await page.route("**/assets/image", route => route.fulfill({ path: png }))
  await page.goto("/dashboard?campaign=1")
  const cover = page.getByRole("button", { name: "Enlarge Coast" })
  await cover.click()
  const viewer = page.getByRole("dialog")
  await viewer.getByRole("button", { name: "Actual size" }).click()
  await expect(viewer.getByRole("button", { name: "Fit image" })).toBeVisible()
  await viewer.getByRole("button", { name: "Close" }).click()
  await expect(cover).toBeFocused()
})
