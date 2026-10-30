import { describe, expect, it } from 'vitest'
import { formatSimulationTime } from './simulationTime'

describe('simulation time presentation', () => {
  it('shows seconds so fixed-step progress is immediately visible', () => {
    expect(formatSimulationTime(90_061)).toBe('Day 2 — 01:01:01')
  })
})
