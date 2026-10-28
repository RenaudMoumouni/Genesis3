<script setup lang="ts">
import { useSimulationStore } from '../stores/simulation'
import { useWebSocket } from '../composables/useWebSocket'
import { makeCommand } from '../protocol/messages'

const sim = useSimulationStore()
const { send } = useWebSocket()

const speeds = [0.5, 1, 2, 5]

function togglePause() {
  send(makeCommand(sim.paused ? 'resume' : 'pause'))
}

function setSpeed(s: number) {
  send(makeCommand('set_speed', s))
}
</script>

<template>
  <div class="sim-controls">
    <div class="control-row">
      <button class="btn" @click="togglePause">
        {{ sim.paused ? '▶ Play' : '⏸ Pause' }}
      </button>
    </div>
    <div class="control-row">
      <span class="label">Speed</span>
      <button
        v-for="s in speeds"
        :key="s"
        class="btn btn-sm"
        :class="{ active: sim.speed === s }"
        @click="setSpeed(s)"
      >
        {{ s }}x
      </button>
    </div>
  </div>
</template>

<style scoped>
.sim-controls {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.control-row {
  display: flex;
  align-items: center;
  gap: 6px;
}
.label {
  font-size: 0.8rem;
  color: #999;
  min-width: 40px;
}
.btn {
  background: #2a2a4a;
  color: #e0e0e0;
  border: 1px solid #3a3a5a;
  border-radius: 4px;
  padding: 6px 12px;
  cursor: pointer;
  font-size: 0.85rem;
  transition: background 0.15s;
}
.btn:hover {
  background: #3a3a5a;
}
.btn-sm {
  padding: 4px 8px;
  font-size: 0.75rem;
}
.btn.active {
  background: #4a6fa5;
  border-color: #5a8fd5;
}
</style>
