<script setup lang="ts">
import { computed } from 'vue'
import { useSimulationStore } from '../stores/simulation'
import ConnectionIndicator from './ConnectionIndicator.vue'
import { formatSimulationTime } from './simulationTime'

const sim = useSimulationStore()

const simTime = computed(() => formatSimulationTime(sim.time))
</script>

<template>
  <header class="top-bar">
    <div class="title">Genesis 3</div>
    <div class="sim-time">{{ simTime }}</div>
    <ConnectionIndicator />
  </header>
</template>

<style scoped>
.top-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  height: 44px;
  background: #12122a;
  border-bottom: 1px solid #2a2a4a;
  flex-shrink: 0;
}
.title {
  font-size: 1.1rem;
  font-weight: 600;
  letter-spacing: 0.5px;
  color: #c8d8f0;
}
.sim-time {
  font-size: 0.85rem;
  color: #8899bb;
  font-variant-numeric: tabular-nums;
}
</style>
