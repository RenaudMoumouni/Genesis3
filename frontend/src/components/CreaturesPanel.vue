<script setup lang="ts">
import { computed } from 'vue'
import { useCreatureStore } from '../stores/creatures'
import { creatureRows, orderedCreaturePoses } from './creaturePresentation'

const creatures = useCreatureStore()
const poses = computed(() => orderedCreaturePoses(creatures.currentPoses?.items ?? []))
const selectedPose = computed(() => (
  poses.value.find((pose) => pose.id === creatures.selectedId) ?? null
))
const rows = computed(() => creatureRows(
  selectedPose.value,
  creatures.selectedId ? creatures.statusById.get(creatures.selectedId) ?? null : null,
))
const population = computed(() => creatures.summary
  ? `${creatures.summary.aliveCount} alive · ${creatures.summary.deadCount} dead`
  : 'Waiting for creature data')

function select(event: Event) {
  creatures.selectCreature((event.target as HTMLSelectElement).value || null)
}
</script>

<template>
  <p class="population">{{ population }}</p>
  <select class="creature-select" :value="creatures.selectedId ?? ''" @change="select">
    <option value="">Select an individual</option>
    <option v-for="pose in poses" :key="pose.id" :value="pose.id">
      {{ pose.id }} — {{ pose.alive ? 'alive' : 'dead' }}
    </option>
  </select>
  <dl v-if="rows.length" class="creature-stats">
    <template v-for="row in rows" :key="row.label">
      <dt>{{ row.label }}</dt><dd>{{ row.value }}</dd>
    </template>
  </dl>
</template>

<style scoped>
.population { margin: 0 0 7px; color: #8d96a8; font-size: 0.72rem; }
.creature-select {
  box-sizing: border-box; width: 100%; margin-bottom: 9px; padding: 5px;
  color: #dcebdc; background: #20203d; border: 1px solid #3d4261; border-radius: 3px;
  font-size: 0.7rem;
}
.creature-stats { display: grid; grid-template-columns: 1fr auto; gap: 5px 10px; font-size: 0.72rem; }
dt { color: #8d96a8; }
dd { color: #dcebdc; text-align: right; }
</style>
