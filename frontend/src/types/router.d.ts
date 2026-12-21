import "vue-router"
import type { CampaignCapability } from "./DataTransferObjects"

declare module "vue-router" {
  interface RouteMeta {
    label?: string
    showInSubmenu?: boolean
    capability?: CampaignCapability
    public?: boolean
    requiresAuth?: boolean
    authPage?: boolean
    accountPage?: boolean
    hostedOnly?: boolean
    systemAdmin?: boolean
  }
}
