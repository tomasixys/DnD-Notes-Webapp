import type { Page } from "@playwright/test"

// Capture all API calls, including unexpected ones, so a local backend is safe.
export async function mockCampaign(page: Page, role: "owner" | "member" = "owner", name = "Coast") {
  const capabilities = ["shared_resource.write", "character.self_create"]
  if (role === "owner") capabilities.push("character.assign")
  await page.route("**/api/**", route => route.abort())
  await page.route("**/api/auth/session", route => route.fulfill({ json: {
    authentication_required: false,
    user: { id: 1, username: "local", system_role: "user" },
  } }))
  await page.route("**/api/campaigns", route => route.fulfill({ json: [{
    id: 1, name, capabilities, membership_role: role,
    assigned_character_person_id: null, session_count: 2,
  }] }))
  await page.route("**/api/campaigns/1/gallery/**", route => route.fulfill({ json: { images: [], can_upload: true } }))
  await page.route("**/api/campaigns/1/changes*", route => route.fulfill({
    json: { cursor: 0, changes: [] },
  }))
}
