import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { ClockState, WorldStateMsg } from '../protocol/messages'

export const useSimulationStore = defineStore('simulation', () => {
  const clock = ref<ClockState | null>(null)
  const modules = ref<Record<string, unknown>>({})
  const speed = ref(1)
  const paused = ref(false)

  const time = computed(() => clock.value?.time ?? 0)
  const tickCount = computed(() => clock.value?.tick_count ?? 0)

  function updateFromServer(msg: WorldStateMsg) {
    clock.value = msg.clock
    modules.value = msg.modules
    speed.value = msg.speed
    paused.value = msg.paused
  }

  function reset() {
    clock.value = null
    modules.value = {}
    speed.value = 1
    paused.value = false
  }

  return { clock, modules, speed, paused, time, tickCount, updateFromServer, reset }
})
