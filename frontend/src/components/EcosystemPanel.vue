<script setup lang="ts">
import { computed } from 'vue'
import { useEcosystemStore } from '../stores/ecosystem'
import { ecosystemRows } from './ecosystemPresentation'

const ecosystem = useEcosystemStore()
const rows = computed(() => ecosystemRows(ecosystem.weather, ecosystem.summary))
</script>

<template>
  <dl class="ecosystem-stats">
    <template v-for="row in rows" :key="row.label">
      <dt>{{ row.label }}</dt><dd>{{ row.value }}</dd>
    </template>
  </dl>
</template>

<style scoped>
.ecosystem-stats { display: grid; grid-template-columns: 1fr auto; gap: 5px 10px; font-size: 0.72rem; }
dt { color: #8d96a8; }
dd { color: #dcebdc; text-align: right; }
</style>
