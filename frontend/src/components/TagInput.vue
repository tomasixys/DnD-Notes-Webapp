<script setup lang="ts">
import { computed, nextTick, ref, useId } from "vue"
import { useTagSuggestions } from "@/composables/useTagSuggestions"
import { resourceLabels } from "@/types/tagTypes"
import { activeTag, matchTags, type RelationshipField } from "@/utils/tagInput"

const props = defineProps<{
  label: string
  placeholder?: string
  relationship?: RelationshipField
  excludeId?: number
  disabled?: boolean
}>()
const text = defineModel<string>({ required: true })
const { entries, loading, failed, load } = useTagSuggestions()
const id = useId()
const input = ref<HTMLInputElement | null>(null)
const open = ref(false)
const above = ref(false)
const caret = ref(0)
const selected = ref(-1)
const token = computed(() => activeTag(text.value, caret.value, !!props.relationship))
const options = computed(() => matchTags(entries.value ?? [], token.value, props.relationship, props.excludeId))
const expanded = computed(() => open.value && options.value.length > 0 && !props.disabled)

function show() {
  const field = input.value
  if (!field) return
  caret.value = field.selectionStart ?? text.value.length
  selected.value = -1
  const bounds = field.getBoundingClientRect()
  const below = window.innerHeight - bounds.bottom
  above.value = (!props.relationship && bounds.top >= 260) || (below < 260 && bounds.top > below)
  open.value = true
}

function focus() {
  show()
  void load()
}

function close() {
  open.value = false
  selected.value = -1
}

async function choose(index: number) {
  const option = options.value[index]
  if (!option || option.ambiguous) return
  const { start, end } = token.value
  const before = text.value.slice(0, start) + (start ? " " : "")
  const after = text.value.slice(end)
  const position = before.length + option.value.length
  text.value = before + option.value + after
  await nextTick()
  input.value?.focus()
  input.value?.setSelectionRange(position, position)
  close()
}

function handleKey(event: KeyboardEvent) {
  if (event.isComposing) return
  if (event.key === "Escape" && open.value) {
    event.preventDefault()
    event.stopPropagation()
    close()
  } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault()
    if (!open.value) focus()
    const count = options.value.length
    if (!count) return
    const step = event.key === "ArrowDown" ? 1 : -1
    selected.value = selected.value < 0 ? (step > 0 ? 0 : count - 1)
      : (selected.value + count + step) % count
    void nextTick(() => document.getElementById(id + "-" + selected.value)?.scrollIntoView({ block: "nearest" }))
  } else if (event.key === "Enter" && expanded.value && selected.value >= 0) {
    event.preventDefault()
    void choose(selected.value)
  }
}
</script>

<template>
  <div class="tag-field">
    <label :for="id">{{ label }}</label>
    <div class="control">
      <input
        :id="id" ref="input" v-model="text" type="text" role="combobox"
        :placeholder="placeholder" :disabled="disabled" autocomplete="off"
        aria-autocomplete="list" :aria-expanded="expanded" :aria-controls="id + '-list'"
        :aria-describedby="id + '-hint'"
        :aria-activedescendant="expanded && selected >= 0 ? id + '-' + selected : undefined"
        @focus="focus" @input="show" @click="show" @blur="close" @keydown="handleKey"
        @keyup.left="show" @keyup.right="show" @keyup.home="show" @keyup.end="show"
      />
      <ul
        v-show="expanded" :id="id + '-list'" role="listbox" :aria-label="label + ' suggestions'"
        :class="{ above }"
      >
        <li
          v-for="(option, index) in options" :id="id + '-' + index" :key="option.value"
          role="option" :aria-selected="selected === index" :aria-disabled="option.ambiguous"
          @mousedown.prevent @click="choose(index)"
        >
          <span>{{ option.label }}</span>
          <small>
            {{ option.referenceType ? resourceLabels[option.referenceType] : "Tag" }}
            {{ option.ambiguous ? " · Multiple matches" : "" }}
          </small>
        </li>
      </ul>
    </div>
    <small :id="id + '-hint'" class="hint" aria-live="polite">
      <template v-if="open && loading">Loading suggestions…</template>
      <template v-else-if="open && failed">Suggestions unavailable. Type a value or refocus to retry.</template>
      <template v-else-if="open && !options.length && token.query">No suggestions. You can still type a value.</template>
      <template v-else-if="!relationship">Choose an entry to link it, or type a tag. Separate tags with commas.</template>
    </small>
  </div>
</template>

<style scoped>
.tag-field {
  min-width: 0;
  display: grid;
  align-content: start;
  gap: 0.35rem;
}

.control {
  position: relative;
}

.hint {
  color: var(--color-text-muted);
}

.hint:empty {
  display: none;
}

ul {
  position: absolute;
  z-index: 5;
  top: calc(100% + 0.25rem);
  inset-inline: 0;
  margin: 0;
  padding: 0.25rem;
  list-style: none;
  max-height: min(15rem, 36dvh);
  overflow-y: auto;
  overscroll-behavior: contain;
  border: 1px solid var(--color-border);
  border-radius: 0.6rem;
  background: var(--color-bg-panel);
  box-shadow: var(--shadow-soft);
}

ul.above {
  top: auto;
  bottom: calc(100% + 0.25rem);
}

li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.25rem 1rem;
  padding: 0.65rem;
  min-height: 2.75rem;
  overflow-wrap: anywhere;
  border-radius: 0.35rem;
  cursor: pointer;
}

li small {
  color: var(--color-accent-soft);
}

li[aria-disabled="true"] {
  color: var(--color-text-muted);
  cursor: default;
}

li:hover, li[aria-selected="true"] {
  background: var(--color-bg-soft);
  box-shadow: inset 3px 0 var(--color-accent);
}
</style>
