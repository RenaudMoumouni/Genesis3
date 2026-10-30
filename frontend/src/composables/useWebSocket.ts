import { onUnmounted } from 'vue'
import { useSimulationStore } from '../stores/simulation'
import { useConnectionStore } from '../stores/connection'
import { useEcosystemStore } from '../stores/ecosystem'
import { useCreatureStore } from '../stores/creatures'
import type { WorldStateMsg, CommandMsg } from '../protocol/messages'
import { parseEcosystemModule } from '../protocol/ecosystem'
import { parseCreatureModule } from '../protocol/creatures'

const WS_PORT = import.meta.env.VITE_WS_PORT ?? '8001'
const WS_URL = `ws://${window.location.hostname || 'localhost'}:${WS_PORT}/ws`

let socket: WebSocket | null = null
let reconnectTimer: ReturnType<typeof setTimeout> | null = null
let reconnectDelay = 500
const MAX_RECONNECT_DELAY = 5000

function connect() {
  const sim = useSimulationStore()
  const conn = useConnectionStore()
  const ecosystem = useEcosystemStore()
  const creatures = useCreatureStore()

  if (socket && socket.readyState <= WebSocket.OPEN) return

  conn.setStatus('connecting')
  socket = new WebSocket(WS_URL)

  socket.onopen = () => {
    ecosystem.beginConnection()
    creatures.beginConnection()
    conn.setStatus('connected')
    reconnectDelay = 500
  }

  socket.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data) as WorldStateMsg
      if (msg.type === 'world_state') {
        sim.updateFromServer(msg)
        const snapshot = parseEcosystemModule(msg.modules.ecosystem)
        if (snapshot) ecosystem.applySnapshot(snapshot)
        const creatureSnapshot = parseCreatureModule(msg.modules.creatures)
        if (creatureSnapshot) creatures.applySnapshot(creatureSnapshot)
      }
    } catch { /* ignore malformed */ }
  }

  socket.onclose = () => {
    conn.setStatus('disconnected')
    socket = null
    scheduleReconnect()
  }

  socket.onerror = () => {
    socket?.close()
  }
}

function scheduleReconnect() {
  if (reconnectTimer) return
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null
    reconnectDelay = Math.min(reconnectDelay * 2, MAX_RECONNECT_DELAY)
    connect()
  }, reconnectDelay)
}

function send(msg: CommandMsg) {
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify(msg))
  }
}

function disconnect() {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer)
    reconnectTimer = null
  }
  if (socket) {
    socket.onclose = null
    socket.close()
    socket = null
  }
  const conn = useConnectionStore()
  conn.setStatus('disconnected')
}

export function useWebSocket() {
  onUnmounted(() => {
    disconnect()
  })

  return { connect, disconnect, send }
}
