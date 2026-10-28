<script setup lang="ts">
import { onMounted } from 'vue'
import TopBar from './components/TopBar.vue'
import ViewportCanvas from './components/ViewportCanvas.vue'
import SidePanel from './components/SidePanel.vue'
import { useWebSocket } from './composables/useWebSocket'

const { connect } = useWebSocket()

onMounted(() => {
  connect()
})
</script>

<template>
  <div class="app-layout">
    <TopBar />
    <div class="main-area">
      <ViewportCanvas />
      <SidePanel />
    </div>
  </div>
</template>

<style scoped>
.app-layout {
  display: flex;
  flex-direction: column;
  height: 100vh;
  overflow: hidden;
}
.main-area {
  display: flex;
  flex: 1;
  min-height: 0;
}
</style>
