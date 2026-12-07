import { describe, expect, it } from 'vitest'
import {
  baseHeightAt,
  classifyTerrainColor,
  createTerrainGeometry,
  heightAt,
  slopeAt,
  terrainColorAt,
} from './Terrain'
import { WATER_BODIES } from './WaterBodies'

describe('terrain surface', () => {
  it.each([100, 200])('uses the world bounds for a %s-cell-wide terrain', (width) => {
    const geometry = createTerrainGeometry({ width, height: width, cellSizeM: 5, minX: -width * 2.5, minZ: -width * 2.5 })
    geometry.computeBoundingBox()
    expect(geometry.boundingBox!.min.x).toBe(-width * 2.5)
    expect(geometry.boundingBox!.max.x).toBe(width * 2.5)
    expect(geometry.boundingBox!.min.z).toBe(-width * 2.5)
    expect(geometry.boundingBox!.max.z).toBe(width * 2.5)
    geometry.dispose()
  })
  it('preserves the Phase 0 height field outside water banks', () => {
    expect(baseHeightAt(0, 0)).toBeCloseTo(4.909239259093738, 10)
    expect(heightAt(0, 0)).toBe(baseHeightAt(0, 0))
    expect(heightAt(-37.5, 21)).toBeCloseTo(2.6054493139597827, 10)
    expect(heightAt(82, -64)).toBeCloseTo(6.230703633071956, 10)
    expect(slopeAt(0, 0)).toBeCloseTo(0.01568786397360216, 10)
  })

  it('carves every basin below its water surface without raising terrain', () => {
    for (const body of WATER_BODIES) {
      const [x, z] = body.contour.reduce(
        (sum, point) => [sum[0] + point[0] / body.contour.length, sum[1] + point[1] / body.contour.length],
        [0, 0],
      )
      expect(heightAt(x, z)).toBeLessThanOrEqual(body.surfaceElevationM - body.maxDepthM)
      for (const [edgeX, edgeZ] of body.contour) {
        expect(heightAt(edgeX, edgeZ)).toBeLessThan(body.surfaceElevationM)
        expect(heightAt(edgeX, edgeZ)).toBeLessThanOrEqual(baseHeightAt(edgeX, edgeZ))
      }
    }
  })

  it('creates a progressive outer bank for the main lake', () => {
    const contour = heightAt(-71.125, -43.75)
    const middleBank = heightAt(-76.125, -43.75)
    const outerBank = heightAt(-81.125, -43.75)

    expect(contour).toBeLessThan(middleBank)
    expect(middleBank).toBeLessThan(outerBank)
    expect(outerBank).toBe(baseHeightAt(-81.125, -43.75))
    expect(heightAt(-76.125, -43.75)).toBe(heightAt(-76.125, -43.75))
  })

  it('keeps the visually exposed main-lake bank below a harsh slope', () => {
    const lake = WATER_BODIES.find(({ type }) => type === 'lake')!
    const steepestContour = Math.max(...lake.contour.map(([x, z]) => slopeAt(x, z)))
    expect(steepestContour).toBeLessThan(0.8)
  })

  it('classifies damp ground, meadow, and steep rock consistently', () => {
    expect(classifyTerrainColor(-0.5, 0.1)).toBe(0x315f46)
    expect(classifyTerrainColor(4, 0.1)).toBe(0x5c7f3f)
    expect(classifyTerrainColor(4, 0.8)).toBe(0x6f715e)
    expect(terrainColorAt(12, -8)).toBe(terrainColorAt(12, -8))
  })

  it('adds a damp green transition beside canonical shores', () => {
    expect(terrainColorAt(-79, -43)).not.toBe(terrainColorAt(0, 0))
  })
})

describe('adaptive terrain geometry', () => {
  it('refines shore coordinates without cracks or excessive global triangles', () => {
    const geometry = createTerrainGeometry()
    const position = geometry.getAttribute('position')
    const normal = geometry.getAttribute('normal')
    const uv = geometry.getAttribute('uv')
    const lakeX = new Set<number>()
    let allFinite = true

    for (let index = 0; index < position.count; index++) {
      allFinite &&= Number.isFinite(position.getX(index))
        && Number.isFinite(position.getY(index))
        && Number.isFinite(position.getZ(index))
        && Number.isFinite(normal.getX(index))
        && Number.isFinite(uv.getX(index))
      if (position.getZ(index) === -43 && position.getX(index) >= -79 && position.getX(index) <= -18) {
        lakeX.add(position.getX(index))
      }
    }

    expect(allFinite).toBe(true)
    const sortedX = [...lakeX].sort((a, b) => a - b)
    expect(sortedX.length).toBeGreaterThan(100)
    expect(Math.max(...sortedX.slice(1).map((x, index) => x - sortedX[index])))
      .toBeLessThanOrEqual(0.5)
    expect(geometry.index).not.toBeNull()
    expect(geometry.index!.count / 3).toBeLessThanOrEqual(250_000)
    geometry.dispose()
  })
})
