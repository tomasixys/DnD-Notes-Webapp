import { onScopeDispose, shallowRef } from "vue"

type Confirmation = {
  title: string
  message: string
  confirmText: string
  resolve: (accepted: boolean) => void
}

export const pendingConfirmation = shallowRef<Confirmation | null>(null)

export function answerConfirmation(accepted: boolean) {
  const pending = pendingConfirmation.value
  pendingConfirmation.value = null
  pending?.resolve(accepted)
}

export function useConfirmation() {
  // A refresh may replace the caller while its dialog is still open.
  let owned: Confirmation | null = null
  onScopeDispose(() => {
    if (pendingConfirmation.value === owned) answerConfirmation(false)
  })

  return (title: string, confirmText: string, message: string) => {
    if (pendingConfirmation.value) return Promise.resolve(false)
    return new Promise<boolean>(resolve => {
      owned = { title, confirmText, message, resolve }
      pendingConfirmation.value = owned
    })
  }
}
