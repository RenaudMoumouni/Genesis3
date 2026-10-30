<script setup lang="ts">
import { ref } from 'vue'
import SimControls from './SimControls.vue'
import EcosystemPanel from './EcosystemPanel.vue'
import CreaturesPanel from './CreaturesPanel.vue'

const collapsed = ref(false)
</script>

<template>
  <aside class="side-panel" :class="{ collapsed }">
    <button class="toggle-btn" @click="collapsed = !collapsed">
      {{ collapsed ? '◀' : '▶' }}
    </button>
    <div v-show="!collapsed" class="panel-content">
      <section class="panel-section">
        <h3>Simulation</h3>
        <SimControls />
      </section>
      <section class="panel-section">
        <h3>Ecosystem</h3>
        <EcosystemPanel />
      </section>
      <section class="panel-section">
        <h3>Creatures</h3>
        <CreaturesPanel />
      </section>
      <section class="panel-section future">
        <h3>Experiments</h3>
        <p class="placeholder">Future</p>
      </section>
    </div>
  </aside>
</template>

<style scoped>
.side-panel {
  position: relative;
  width: 260px;
  background: #14142e;
  border-left: 1px solid #2a2a4a;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  transition: width 0.2s;
  overflow: hidden;
}
.side-panel.collapsed {
  width: 32px;
}
.toggle-btn {
  position: absolute;
  top: 8px;
  left: 6px;
  background: none;
  border: none;
  color: #667;
  cursor: pointer;
  font-size: 0.7rem;
  z-index: 1;
  padding: 4px;
}
.panel-content {
  padding: 40px 14px 14px;
  overflow-y: auto;
  flex: 1;
}
.panel-section {
  margin-bottom: 20px;
}
.panel-section h3 {
  font-size: 0.75rem;
  text-transform: uppercase;
  letter-spacing: 1px;
  color: #667;
  margin: 0 0 10px;
}
.future {
  opacity: 0.4;
}
.placeholder {
  font-size: 0.75rem;
  color: #556;
  margin: 0;
}
</style>
