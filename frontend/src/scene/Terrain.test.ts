import { describe, expect, it } from 'vitest'
import { classifyTerrainColor, heightAt, slopeAt, terrainColorAt } from './Terrain'

describe('terrain surface', () => {
  it('preserves the Phase 0 height field', () => {
    expect(heightAt(0, 0)).toBeCloseTo(4.909239259093738, 10)
    expect(heightAt(-37.5, 21)).toBeCloseTo(2.6054493139597827, 10)
    expect(heightAt(82, -64)).toBeCloseTo(6.230703633071956, 10)
    expect(slopeAt(0, 0)).toBeCloseTo(0.01568786397360216, 10)
  })

  it('classifies damp ground, meadow, and steep rock consistently', () => {
    expect(classifyTerrainColor(-0.5, 0.1)).toBe(0x365538)
    expect(classifyTerrainColor(4, 0.1)).toBe(0x526b3c)
    expect(classifyTerrainColor(4, 0.8)).toBe(0x6a6557)
    expect(terrainColorAt(12, -8)).toBe(terrainColorAt(12, -8))
  })
})
