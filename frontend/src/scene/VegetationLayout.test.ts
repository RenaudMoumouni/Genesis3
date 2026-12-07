import { describe, expect, it } from 'vitest'
import {
  createProceduralVegetationLayout,
  type TerrainSampler,
  type VegetationInstance,
} from './VegetationLayout'

const flatTerrain: TerrainSampler = {
  heightAt: () => 2,
  slopeAt: () => 0.05,
  isAquaticAt: () => false,
  distanceToWater: () => 10,
}

describe('createProceduralVegetationLayout', () => {
  it('spreads vegetation across the configured world and respects its edges', () => {
    const layout = createProceduralVegetationLayout(flatTerrain, 42, {
      width: 200, height: 100, cellSizeM: 5, minX: -500, minZ: -250,
    })
    const items = [...layout.trees, ...layout.grass, ...layout.rocks]
    expect(items.some(({ x }) => Math.abs(x) > 200)).toBe(true)
    expect(items.every(({ x, z }) => x >= -500 && x < 500 && z >= -250 && z < 250)).toBe(true)
  })
  it('returns identical transforms for the same seed', () => {
    expect(createProceduralVegetationLayout(flatTerrain, 42))
      .toEqual(createProceduralVegetationLayout(flatTerrain, 42))
  })

  it('changes transforms when the seed changes', () => {
    expect(createProceduralVegetationLayout(flatTerrain, 42))
      .not.toEqual(createProceduralVegetationLayout(flatTerrain, 43))
  })

  it('keeps plants out of canonical water shores and off steep slopes', () => {
    const terrain: TerrainSampler = {
      heightAt: () => 2,
      slopeAt: (_x, z) => z < 0 ? 0.9 : 0.05,
      isAquaticAt: (x) => x < 0,
      distanceToWater: (x) => x,
    }

    const layout = createProceduralVegetationLayout(terrain, 42)
    const plants = [...layout.trees, ...layout.grass]

    expect(plants.length).toBeGreaterThan(0)
    expect(plants.every(({ x, y, z }) => (
      y === terrain.heightAt(x, z)
      && !terrain.isAquaticAt(x, z)
      && terrain.distanceToWater(x, z) > 0
      && terrain.slopeAt(x, z) <= 0.45
    ))).toBe(true)
  })

  it('keeps trees beyond the outer bank while allowing grass near dry shores', () => {
    const terrain: TerrainSampler = {
      ...flatTerrain,
      distanceToWater: (x) => Math.abs(x),
    }
    const layout = createProceduralVegetationLayout(terrain, 42)

    expect(layout.trees.every(({ x, z }) => terrain.distanceToWater(x, z) >= 1)).toBe(true)
    expect(layout.grass.every(({ x, z }) => terrain.distanceToWater(x, z) >= 0.2)).toBe(true)
  })

  it('keeps tree trunks at least three metres apart', () => {
    const trees = createProceduralVegetationLayout(flatTerrain, 42).trees

    expect(trees.length).toBeGreaterThan(1)
    expect(minimumDistance(trees)).toBeGreaterThanOrEqual(3)
  })

  it('returns an empty layout when no dry terrain is eligible', () => {
    const submerged: TerrainSampler = {
      heightAt: () => -2,
      slopeAt: () => 0,
      isAquaticAt: () => true,
      distanceToWater: () => -1,
    }

    expect(createProceduralVegetationLayout(submerged, 42)).toEqual({
      trees: [],
      grass: [],
      rocks: [],
    })
  })
})

function minimumDistance(instances: VegetationInstance[]): number {
  let minimum = Infinity
  for (let i = 0; i < instances.length; i++) {
    for (let j = i + 1; j < instances.length; j++) {
      minimum = Math.min(minimum, Math.hypot(
        instances[i].x - instances[j].x,
        instances[i].z - instances[j].z,
      ))
    }
  }
  return minimum
}
