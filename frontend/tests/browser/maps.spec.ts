import { expect, test } from "@playwright/test"
import { mockCampaign } from "./campaign"

const target = { id: 7, kind: "location", label: "Keep", character: false }
const map = {
  id: 4, revision: 3, name: "Castle", category: "Building", description: "Hidden gates",
  tags: ["siege"], links: [target],
}
const png = "public/icons8-dungeons-and-dragons-color-32.png"

test.beforeEach(async ({ page }) => {
  await mockCampaign(page)
  await page.route("**/api/campaigns/1/maps", route => route.fulfill({ json: [map] }))
  await page.route("**/api/campaigns/1/maps/targets", route => route.fulfill({ json: [target] }))
  await page.route("**/api/campaigns/1/maps/4/image*", route => route.fulfill({ path: "src/assets/banner.png" }))
  await page.route("**/api/campaigns/1/gallery", route => route.fulfill({
    json: { images: [], can_upload: false, maps: [] },
  }))
})

test("browse maps, zoom, drag, reset, enter fullscreen and follow a link", async ({ page }) => {
  await page.goto("/gallery?campaign=1")
  await page.getByRole("link", { name: "Maps", exact: true }).click()
  await expect(page.locator(".map-grid img")).toHaveAttribute("src", /thumbnail=true/)
  await page.getByRole("link", { name: /Castle/ }).click()
  await expect(page).toHaveURL(/gallery\/maps\/4\?campaign=1$/)
  const stage = page.locator(".stage")
  const image = stage.locator("img")
  await expect(image).toBeVisible()
  const initial = await image.getAttribute("style")
  await stage.hover()
  await page.mouse.wheel(0, -600)
  await expect.poll(() => image.getAttribute("style")).not.toEqual(initial)
  const zoomed = await image.getAttribute("style")
  const box = (await stage.boundingBox())!
  await page.mouse.down()
  await page.mouse.move(box.x + box.width * .65, box.y + box.height * .65)
  await page.mouse.up()
  await expect.poll(() => image.getAttribute("style")).not.toEqual(zoomed)
  await page.getByRole("button", { name: "Fit map" }).click()
  await expect(image).toHaveAttribute("style", initial!)
  await page.getByRole("button", { name: "Fullscreen" }).click()
  await page.getByRole("button", { name: "Exit fullscreen" }).click()
  await expect(page.getByRole("link", { name: /Location · Keep/ })).toHaveAttribute("href", "/locations/7?campaign=1")
  await page.getByRole("link", { name: "All maps" }).click()
  await expect(page.getByLabel("Filter maps")).toBeVisible()
})

test("upload, link, edit and delete with the latest revision", async ({ page }) => {
  await page.route("**/api/campaigns/1/maps", route => {
    if (route.request().method() === "GET") return route.fulfill({ json: [] })
    const body = route.request().postData()!
    expect(body).toContain('"links":[{"kind":"location","id":7}]')
    expect(body).toContain('name="image"')
    return route.fulfill({ json: map })
  })
  await page.route("**/maps/4?expected_revision=3", route => {
    expect(route.request().method()).toBe("PUT")
    expect(route.request().postData()).toContain('"links":[]')
    return route.fulfill({ json: { ...map, name: "Tower", revision: 4, links: [] } })
  })
  await page.route("**/maps/4?expected_revision=4", route => {
    expect(route.request().method()).toBe("DELETE")
    return route.fulfill({ json: { deleted_id: 4 } })
  })
  await page.goto("/gallery/maps?campaign=1")
  await page.getByRole("button", { name: "Add map" }).click()
  await page.getByLabel("Map name").fill("Castle")
  await page.getByLabel("Map image").setInputFiles(png)
  await page.getByLabel("Category").selectOption("Building")
  await page.getByRole("button", { name: /Location · Keep/ }).click()
  await page.getByRole("button", { name: "Save map" }).click()
  await page.getByRole("button", { name: "Edit map" }).click()
  await page.getByLabel("Map name").fill("Tower")
  await page.getByRole("button", { name: /Unlink/ }).click()
  await page.getByRole("button", { name: "Save map" }).click()
  await expect(page.getByRole("heading", { name: "Tower" })).toBeVisible()
  await page.getByRole("button", { name: "Delete map" }).click()
  await page.getByRole("dialog").getByRole("button", { name: "Delete map" }).click()
  await expect(page.getByText(/No maps yet/)).toBeVisible()
})

test("promote a gallery attachment without resending the image", async ({ page }) => {
  await page.route("**/api/campaigns/1/gallery", route => route.fulfill({ json: {
    images: [{ url: "campaigns/1/gallery/abc", caption: "Castle", source: "Keep", parent_type: "location",
      parent_id: 7, character: false, can_delete: true }], can_upload: false,
  } }))
  await page.route("**/gallery/abc*", route => route.fulfill({ path: png }))
  await page.route("**/api/campaigns/1/maps", route => {
    if (route.request().method() === "GET") return route.fulfill({ json: [map] })
    expect(route.request().postData()).toContain('name="gallery_id"')
    expect(route.request().postData()).not.toContain('name="image"')
    return route.fulfill({ json: map })
  })
  await page.goto("/gallery?campaign=1")
  await page.locator(".image-card").click()
  await page.getByRole("button", { name: "Promote to map" }).click()
  await expect(page.getByLabel("Map name")).toHaveValue("Castle")
  await page.getByRole("button", { name: "Promote to map" }).click()
  await expect(page).toHaveURL(/gallery\/maps\/4\?campaign=1$/)
})

test("map search links are campaign-aware", async ({ page }) => {
  await page.route("**/api/campaigns/1/search", route => {
    expect(route.request().postDataJSON().resource_types).toEqual(["map"])
    return route.fulfill({ json: { results: [{
      campaign_id: 1, resource_type: "map", resource_id: 4, title: "Castle", relevance: 1,
    }] } })
  })
  await page.goto("/search?q=Castle&types=map&campaign=1")
  await expect(page.getByRole("link", { name: "Castle" })).toHaveAttribute("href", "/gallery/maps/4?campaign=1")
})

test.describe("phone", () => {
  test.use({ viewport: { width: 360, height: 740 }, hasTouch: true })
  test("two-finger pinch zooms without widening the page", async ({ page }) => {
    await page.goto("/gallery/maps/4?campaign=1")
    const stage = page.locator(".stage")
    await expect(stage.locator("img")).toBeVisible()
    const initial = await stage.locator("img").getAttribute("style")
    const { x, y, width } = (await stage.boundingBox())!
    const cdp = await page.context().newCDPSession(page)
    const points = (d: number) => [-1, 1].map(sign => ({ x: x + width / 2 + sign * d, y: y + 90 }))
    await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: points(25) })
    await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: points(90) })
    await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] })
    await expect.poll(() => stage.locator("img").getAttribute("style")).not.toEqual(initial)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360)
  })
})

test("linked maps open from a resource and campaign viewers have no edit controls", async ({ page }) => {
  await page.route("**/api/campaigns", route => route.fulfill({ json: [{
    id: 1, name: "Coast", capabilities: ["shared_resource.read"], membership_role: "viewer", session_count: 1,
  }] }))
  await page.route("**/api/campaigns/1/sessions", route => route.fulfill({ json: [{
    id: 5, campaign_id: 1, title: "Arrival", date: "2026-01-01", revision: 1, tags: [],
  }] }))
  await page.route("**/gallery/session/5", route => route.fulfill({
    json: { images: [], can_upload: false, maps: [map] },
  }))
  await page.goto("/sessions/5/notes?campaign=1")
  await page.getByRole("link", { name: /Building Castle/ }).click()
  await expect(page.getByRole("heading", { name: "Castle" })).toBeVisible()
  await expect(page.getByRole("button", { name: /Edit map|Delete map/ })).toHaveCount(0)
  await page.getByRole("link", { name: "All maps" }).click()
  await expect(page.getByLabel("Filter maps")).toBeVisible()
  await expect(page.getByRole("button", { name: "Add map" })).toHaveCount(0)
})
