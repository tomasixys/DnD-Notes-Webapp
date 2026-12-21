import { inject, type ComputedRef, type InjectionKey } from "vue"

import type { useSessionDraft } from "@/composables/useSessionDraft"
import type { SessionListItemDto } from "@/types/DataTransferObjects"

export type SessionContext = ReturnType<typeof useSessionDraft> & {
  selectedSession: ComputedRef<SessionListItemDto | null>
  selectedSessionNumber: ComputedRef<number | null>
  upsertSession: (session: SessionListItemDto) => void
  removeSession: (sessionId: number) => void
  openSession: (sessionId: number, replace?: boolean) => Promise<void>
  replaceWithFirstSession: () => Promise<void>
}

export const sessionContextKey: InjectionKey<SessionContext> = Symbol(
  "session-context",
)

export function useSessionContext(): SessionContext {
  const context = inject(sessionContextKey)
  if (!context) {
    throw new Error("Session context is unavailable")
  }
  return context
}
