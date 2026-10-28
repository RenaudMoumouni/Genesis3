export const PROTOCOL_VERSION = 1

export interface ClockState {
  tick_count: number
  time: number
  seed: number
  tick_rate: number
}

export interface WorldStateMsg {
  type: 'world_state'
  protocol: number
  clock: ClockState
  modules: Record<string, unknown>
  speed: number
  paused: boolean
}

export interface CommandMsg {
  type: 'command'
  protocol: number
  action: 'pause' | 'resume' | 'set_speed'
  value?: number
}

export function makeCommand(action: CommandMsg['action'], value?: number): CommandMsg {
  return { type: 'command', protocol: PROTOCOL_VERSION, action, value }
}
