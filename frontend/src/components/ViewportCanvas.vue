<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watchEffect } from 'vue'
import { qualityPresetFromSearch, SceneManager } from '../scene/SceneManager'
import { useSimulationStore } from '../stores/simulation'
import { useEcosystemStore } from '../stores/ecosystem'

const canvasRef = ref<HTMLCanvasElement | null>(null)
let scene: SceneManager | null = null
const simulation = useSimulationStore()
const ecosystem = useEcosystemStore()

onMounted(() => {
  if (canvasRef.value) {
    scene = new SceneManager(canvasRef.value, qualityPresetFromSearch(window.location.search))
  }
})

watchEffect(() => {
  const state = ecosystem.visualState
  if (!scene || !state) return
  scene.applySimulationVisualState({
    ...state,
    dayFraction: ((simulation.time % 86400) + 86400) % 86400 / 86400,
    paused: simulation.paused,
  })
})

onBeforeUnmount(() => {
  scene?.dispose()
  scene = null
})
</script>

<template>
  <canvas ref="canvasRef" class="viewport-canvas" />
</template>

<style scoped>
.viewport-canvas {
  display: block;
  flex: 1 1 0;
  width: 0;
  min-width: 0;
  height: 100%;
}
</style>
