import { describe, expect, it } from 'vitest'
import {
  WATER_BODIES,
  distanceToNearestWater,
  distanceToDryShore,
  isAquaticAt,
  pointInPolygon,
  signedDistanceToContour,
  validateWaterBodies,
  waterBodyAt,
} from './WaterBodies'

const square = [[0, 0], [4, 0], [4, 4], [0, 4]] as const

describe('canonical water geography', () => {
  it('exposes three stable and geographically distinct water bodies', () => {
    expect(WATER_BODIES.map(({ id, type }) => ({ id, type }))).toEqual([
      { id: 'legacy-southwest-pond', type: 'pond' },
      { id: 'central-valley-lake', type: 'lake' },
      { id: 'northeast-meadow-pond', type: 'pond' },
    ])

    const centres = WATER_BODIES.map((body) => body.contour.reduce(
      (sum, [x, z]) => [sum[0] + x / body.contour.length, sum[1] + z / body.contour.length],
      [0, 0],
    ))
    expect(Math.hypot(centres[0][0] - centres[1][0], centres[0][1] - centres[1][1]))
      .toBeGreaterThan(30)
    expect(Math.hypot(centres[1][0] - centres[2][0], centres[1][1] - centres[2][1]))
      .toBeGreaterThan(100)
  })

  it('keeps canonical shoreline segments short enough to avoid angular banks', () => {
    for (const body of WATER_BODIES) {
      const longestEdge = Math.max(...body.contour.map(([x, z], index) => {
        const [nextX, nextZ] = body.contour[(index + 1) % body.contour.length]
        return Math.hypot(nextX - x, nextZ - z)
      }))
      expect(longestEdge).toBeLessThanOrEqual(3.5)
    }
  })

  it('gives the deep lake enough dry-bank width for a gradual transition', () => {
    const lake = WATER_BODIES.find(({ type }) => type === 'lake')!
    expect(lake.shore.outerWidthM).toBeGreaterThanOrEqual(lake.maxDepthM * 2.5)
  })

  it('treats polygon edges and vertices as aquatic boundaries', () => {
    expect(pointInPolygon(2, 2, square)).toBe(true)
    expect(pointInPolygon(2, 0, square)).toBe(true)
    expect(pointInPolygon(0, 0, square)).toBe(true)
    expect(pointInPolygon(5, 2, square)).toBe(false)
    expect(signedDistanceToContour(2, 2, square)).toBeCloseTo(-2)
    expect(signedDistanceToContour(2, 0, square)).toBe(0)
    expect(signedDistanceToContour(5, 2, square)).toBeCloseTo(1)
  })

  it('returns deterministic membership and distance from the canonical data', () => {
    const samples = WATER_BODIES.map((body) => body.contour.reduce(
      (sum, [x, z]) => [sum[0] + x / body.contour.length, sum[1] + z / body.contour.length],
      [0, 0],
    ))

    for (const [index, [x, z]] of samples.entries()) {
      expect(isAquaticAt(x, z)).toBe(true)
      expect(waterBodyAt(x, z)?.id).toBe(WATER_BODIES[index].id)
      expect(distanceToNearestWater(x, z)).toBe(0)
      expect(waterBodyAt(x, z)).toBe(waterBodyAt(x, z))
    }
    expect(isAquaticAt(0, 0)).toBe(false)
    expect(distanceToNearestWater(0, 0)).toBeGreaterThan(10)
  })

  it('measures vegetation clearance from the canonical outer shore', () => {
    const body = WATER_BODIES[0]
    const [x, z] = body.contour[0]

    expect(distanceToDryShore(x, z)).toBeCloseTo(-body.shore.outerWidthM)
    expect(distanceToDryShore(0, 0)).toBeGreaterThan(0)
  })
})

describe('water geography validation', () => {
  it.each([
    ['duplicate IDs', (data: TestDataset) => { data.waterBodies[1].id = data.waterBodies[0].id }, /duplicate/i],
    ['zero area', (data: TestDataset) => { data.waterBodies[0].contour = [[0, 0], [1, 0], [2, 0]] }, /area/i],
    ['self-intersection', (data: TestDataset) => { data.waterBodies[0].contour = [[0, 0], [4, 4], [0, 4], [4, 0]] }, /self-intersect/i],
    ['coordinates beyond the shore-safe bounds', (data: TestDataset) => { data.waterBodies[0].contour[0] = [-99, -99] }, /bounds/i],
    ['invalid depth', (data: TestDataset) => { data.waterBodies[0].maxDepthM = 0 }, /depth/i],
    ['invalid shore width', (data: TestDataset) => { data.waterBodies[0].shore.outerWidthM = -1 }, /shore/i],
    ['overlapping shores', (data: TestDataset) => { data.waterBodies[1].contour = [[8, 0], [12, 0], [12, 4], [8, 4]] }, /overlap/i],
    ['crossing contours without contained vertices', (data: TestDataset) => {
      data.waterBodies[0].shore = { innerWidthM: 0.1, outerWidthM: 0.1 }
      data.waterBodies[1].shore = { innerWidthM: 0.1, outerWidthM: 0.1 }
      data.waterBodies[1].contour = [[1.5, -2], [2.5, -2], [2.5, 6], [1.5, 6]]
    }, /overlap/i],
  ])('rejects %s', (_name, mutate, message) => {
    const data = validDataset()
    mutate(data)
    expect(() => validateWaterBodies(data)).toThrow(message)
  })
})

interface TestBody {
  id: string
  type: string
  contour: number[][]
  surfaceElevationM: number
  maxDepthM: number
  shore: { innerWidthM: number, outerWidthM: number }
}

interface TestDataset {
  version: number
  coordinateSystem: { units: string, xAxis: string, yAxis: string, zAxis: string }
  terrainBounds: { minX: number, maxX: number, minZ: number, maxZ: number }
  waterBodies: TestBody[]
}

function validDataset(): TestDataset {
  return {
    version: 1,
    coordinateSystem: { units: 'metres', xAxis: 'east', yAxis: 'up', zAxis: 'south' },
    terrainBounds: { minX: -100, maxX: 100, minZ: -100, maxZ: 100 },
    waterBodies: [
      {
        id: 'a', type: 'pond', contour: [[0, 0], [4, 0], [4, 4], [0, 4]],
        surfaceElevationM: 1, maxDepthM: 2,
        shore: { innerWidthM: 1, outerWidthM: 2 },
      },
      {
        id: 'b', type: 'lake', contour: [[20, 0], [24, 0], [24, 4], [20, 4]],
        surfaceElevationM: 1, maxDepthM: 3,
        shore: { innerWidthM: 1, outerWidthM: 2 },
      },
      {
        id: 'c', type: 'pond', contour: [[40, 0], [44, 0], [44, 4], [40, 4]],
        surfaceElevationM: 1, maxDepthM: 2,
        shore: { innerWidthM: 1, outerWidthM: 2 },
      },
    ],
  }
}
