import { onScopeDispose, ref } from "vue"

export const feedback = ref("")
let timeout: number | undefined

export function announce(message: string) {
  window.clearTimeout(timeout)
  feedback.value = message
  timeout = window.setTimeout(() => { feedback.value = "" }, 4000)
}

// The operation belongs to the editor. Completion messages survive its
// successful redirect, but a late response cannot complete a replaced view.
export function useOperation() {
  const progress = ref("")
  let active = true
  onScopeDispose(() => { active = false })

  async function run<T>(label: string, perform: () => Promise<T>) {
    if (!active || progress.value) return
    feedback.value = ""
    progress.value = label
    try {
      const result = await perform()
      if (active) return result
    } finally {
      progress.value = ""
    }
  }

  return { progress, run }
}
