import { onUnmounted } from 'vue'
import { useSimulationStore } from '../stores/simulation'
import { useConnectionStore } from '../stores/connection'
import type { WorldStateMsg, CommandMsg } from '../protocol/messages'

const WS_URL = `ws://${window.location.hostname || 'localhost'}:8000/ws`

let socket: WebSocket | null = null
let reconnectTimer: ReturnType<typeof setTimeout> | null = null
let reconnectDelay = 500
const MAX_RECONNECT_DELAY = 5000

function connect() {
  const sim = useSimulationStore()
  const conn = useConnectionStore()

  if (socket && socket.readyState <= WebSocket.OPEN) return

  conn.setStatus('connecting')
  socket = new WebSocket(WS_URL)

  socket.onopen = () => {
    conn.setStatus('connected')
    reconnectDelay = 500
  }

  socket.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data) as WorldStateMsg
      if (msg.type === 'world_state') {
        sim.updateFromServer(msg)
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
