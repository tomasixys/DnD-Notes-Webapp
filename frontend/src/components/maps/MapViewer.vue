<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue"

defineProps<{ src: string, name: string }>()
const viewer = ref<HTMLElement>()
const stage = ref<HTMLElement>()
const image = ref<HTMLImageElement>()
const ready = ref(false)
const failed = ref(false)
const fullscreen = ref(false)
const expanded = ref(false)
const scale = ref(1)
const x = ref(0)
const y = ref(0)
const transform = computed(() => `translate(${x.value}px, ${y.value}px) scale(${scale.value})`)
const pointers = new Map<number, { x: number, y: number }>()
let observer: ResizeObserver | undefined

function fitScale() {
  return Math.min(stage.value!.clientWidth / image.value!.naturalWidth,
    stage.value!.clientHeight / image.value!.naturalHeight)
}

function constrain() {
  const width = stage.value!.clientWidth
  const height = stage.value!.clientHeight
  function limit(position: number, size: number, viewport: number) {
    return size <= viewport ? (viewport - size) / 2 : Math.max(viewport - size, Math.min(0, position))
  }
  x.value = limit(x.value, image.value!.naturalWidth * scale.value, width)
  y.value = limit(y.value, image.value!.naturalHeight * scale.value, height)
}

function fit() {
  if (!ready.value || !stage.value?.clientWidth || !stage.value.clientHeight) return
  scale.value = fitScale()
  x.value = y.value = 0
  constrain()
}

function loaded() {
  ready.value = true
  fit()
}

// Keep the same image coordinate beneath the cursor or pinch midpoint.
function zoom(next: number, cx = stage.value!.clientWidth / 2, cy = stage.value!.clientHeight / 2) {
  if (!ready.value) return
  const fit = fitScale()
  const clamped = Math.max(Math.min(fit, 1), Math.min(Math.max(8, fit * 4), next))
  const ratio = clamped / scale.value
  x.value = cx - (cx - x.value) * ratio
  y.value = cy - (cy - y.value) * ratio
  scale.value = clamped
  constrain()
}

function point(event: MouseEvent) {
  const rect = stage.value!.getBoundingClientRect()
  return { x: event.clientX - rect.left, y: event.clientY - rect.top }
}

function wheel(event: WheelEvent) {
  const anchor = point(event)
  const delta = event.deltaY * (event.deltaMode ? 16 : 1)
  zoom(scale.value * Math.exp(-delta * .002), anchor.x, anchor.y)
}

function down(event: PointerEvent) {
  if (!ready.value || event.button !== 0 || pointers.size >= 2) return
  stage.value!.setPointerCapture(event.pointerId)
  pointers.set(event.pointerId, point(event))
}

function gesture() {
  const [a, b] = pointers.values()
  return b ? {
    x: (a.x + b.x) / 2, y: (a.y + b.y) / 2,
    distance: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)),
  } : { ...a, distance: 1 }
}

function move(event: PointerEvent) {
  if (!pointers.has(event.pointerId)) return
  const before = gesture()
  pointers.set(event.pointerId, point(event))
  const after = gesture()
  x.value += after.x - before.x
  y.value += after.y - before.y
  zoom(scale.value * after.distance / before.distance, after.x, after.y)
}

function keyboard(event: KeyboardEvent) {
  if (!ready.value) return
  switch (event.key) {
    case "+": case "=": zoom(scale.value * 1.4); break
    case "-": zoom(scale.value / 1.4); break
    case "0": fit(); break
    case "ArrowUp": y.value += 50; break
    case "ArrowDown": y.value -= 50; break
    case "ArrowLeft": x.value += 50; break
    case "ArrowRight": x.value -= 50; break
    default: return
  }
  constrain()
  event.preventDefault()
}

function syncFullscreen() {
  fullscreen.value = document.fullscreenElement === viewer.value
}
async function toggleScreen() {
  if (expanded.value) expanded.value = false
  else if (fullscreen.value) await document.exitFullscreen()
  else {
    try {
      await viewer.value!.requestFullscreen()
    } catch {
      expanded.value = true
    }
  }
}
onMounted(() => {
  observer = new ResizeObserver(fit)
  observer.observe(stage.value!)
  document.addEventListener("fullscreenchange", syncFullscreen)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  document.removeEventListener("fullscreenchange", syncFullscreen)
})
</script>

<template>
  <section ref="viewer" class="viewer" :class="{ expanded }" aria-label="Map viewer" @keydown.esc="expanded = false">
    <div class="tools">
      <button type="button" aria-label="Zoom out" :disabled="!ready" @click="zoom(scale / 1.4)">−</button>
      <output>{{ ready ? Math.round(scale * 100) + '%' : '…' }}</output>
      <button type="button" aria-label="Zoom in" :disabled="!ready" @click="zoom(scale * 1.4)">+</button>
      <button type="button" :disabled="!ready" @click="fit">Fit map</button>
      <button type="button" :disabled="!ready" @click="zoom(1)">Actual size</button>
      <button type="button" @click="toggleScreen">{{ expanded || fullscreen ? "Exit fullscreen" : "Fullscreen" }}</button>
    </div>
    <div ref="stage" class="stage" tabindex="0" aria-label="Drag to pan. Use the arrow keys, plus, minus and zero to reset."
      @wheel.prevent="wheel" @keydown="keyboard" @pointerdown="down" @pointermove="move"
      @pointerup="pointers.delete($event.pointerId)" @pointercancel="pointers.delete($event.pointerId)"
      @lostpointercapture="pointers.delete($event.pointerId)">
      <p v-if="failed" role="alert">The map image could not be loaded.</p>
      <p v-else-if="!ready" role="status">Loading map…</p>
      <img ref="image" :src="src" :alt="name" draggable="false" :style="{ transform, visibility: ready ? 'visible' : 'hidden' }"
        @load="loaded" @error="failed = true" />
    </div>
  </section>
</template>

<style scoped>
.viewer { display: flex; flex-direction: column; background: var(--color-bg-panel); }
.viewer:fullscreen, .expanded { height: 100dvh; width: 100%; }
.expanded { position: fixed; inset: 0; z-index: 100; }
.tools { display: flex; flex-wrap: wrap; align-items: center; gap: .45rem; padding: .5rem; }
.tools button { min-height: 2.6rem; padding: .45rem .75rem; }
output { min-width: 4rem; text-align: center; font-variant-numeric: tabular-nums; }
.stage {
  position: relative;
  flex: 1 1 auto;
  height: 62dvh;
  min-height: 0;
  overflow: hidden;
  touch-action: none;
  user-select: none;
  background: #10100f;
  cursor: grab;
}
.stage:active { cursor: grabbing; }
.stage img {
  position: absolute;
  top: 0;
  left: 0;
  max-width: none;
  max-height: none;
  width: auto;
  height: auto;
  transform-origin: top left;
  pointer-events: none;
}
.stage p { text-align: center; }
</style>
