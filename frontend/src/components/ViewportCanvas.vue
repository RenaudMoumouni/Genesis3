<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount } from 'vue'
import { SceneManager } from '../scene/SceneManager'

const canvasRef = ref<HTMLCanvasElement | null>(null)
let scene: SceneManager | null = null

onMounted(() => {
  if (canvasRef.value) {
    scene = new SceneManager(canvasRef.value, 'medium')
  }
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
