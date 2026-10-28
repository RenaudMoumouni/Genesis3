<script setup lang="ts">
import { computed } from 'vue'
import { useConnectionStore } from '../stores/connection'

const conn = useConnectionStore()
const color = computed(() => {
  switch (conn.status) {
    case 'connected': return '#4caf50'
    case 'connecting': return '#ff9800'
    default: return '#f44336'
  }
})
const label = computed(() => {
  switch (conn.status) {
    case 'connected': return 'Connected'
    case 'connecting': return 'Connecting...'
    default: return 'Disconnected'
  }
})
</script>

<template>
  <span class="connection-indicator">
    <span class="dot" :style="{ background: color }" />
    {{ label }}
  </span>
</template>

<style scoped>
.connection-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 0.8rem;
  color: #aaa;
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
</style>
