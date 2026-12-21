<script setup lang="ts">
import ResourceImages from "@/components/ResourceImages.vue"
import { useCharacterContext } from "@/composables/useCharacterContext"

const { character, loading, errorMessage, loadCharacter } = useCharacterContext()
</script>

<template>
  <section class="resource-view">
    <header class="view-header">
      <h2>{{ character ? character.person.name + " · Images" : "Character images" }}</h2>
    </header>
    <article class="resource-detail-panel">
      <p v-if="loading" role="status">Loading character…</p>
      <p v-else-if="errorMessage" role="alert">
        {{ errorMessage }} <button type="button" @click="loadCharacter">Retry</button>
      </p>
      <ResourceImages v-else-if="character" type="person" :id="character.person.id" large />
      <p v-else class="empty-text">Choose or create a character in Overview to see their images.</p>
    </article>
  </section>
</template>
