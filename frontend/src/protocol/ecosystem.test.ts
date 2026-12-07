import { describe, expect, it } from 'vitest'
import { parseEcosystemModule } from './ecosystem'

function snapshot() {
  return {
    schema: 1,
    revision: 2,
    weather: {
      revision: 2, regime: 'rain', temperatureC: 12, relativeHumidity: 0.8,
      cloudCover: 0.9, precipitationMmH: 4, windSpeedMS: 6,
      windDirectionRad: 1, stormIntensity: 0.1, lightningEventId: 0,
    },
    summary: {
      revision: 2, dayIndex: 1, lastTick: 24000, meanSoilMoisture: 0.5,
      minSoilMoisture: 0.2, maxSoilMoisture: 1, totalBiomassKg: 100,
      stressedCellCount: 2, resourceRichCellCount: 3,
      biomeCellCounts: { aquatic: 51, riparian: 80, meadow: 766, woodland: 703 },
    },
    spatial: {
      staticRevision: 1, width: 40, height: 40, cellSizeM: 5, minX: -100, minZ: -100,
      static: {
        revision: 1, biomeId: Array(1600).fill(2), waterFraction: Array(1600).fill(0),
        shoreInfluence: Array(1600).fill(0), fertility: Array(1600).fill(0.5),
      },
      dynamic: {
        revision: 2, soilMoisture: Array(1600).fill(0.5), biomassKgM2: Array(1600).fill(1),
        plantCondition: Array(1600).fill(0.8), resourceKg: Array(1600).fill(5),
      },
    },
  }
}

describe('parseEcosystemModule', () => {
  it.each([100, 200])('accepts a %s-cell-wide world without changing the protocol schema', (width) => {
    const value = snapshot()
    value.spatial.width = width
    value.spatial.height = width
    value.spatial.minX = value.spatial.minZ = -width * 2.5
    for (const section of [value.spatial.static, value.spatial.dynamic]) {
      for (const [name, array] of Object.entries(section)) {
        if (Array.isArray(array)) Object.assign(section, { [name]: Array(width * width).fill(array[0]) })
      }
    }
    expect(parseEcosystemModule(value)?.spatial?.width).toBe(width)
    value.spatial.dynamic.soilMoisture.pop()
    expect(parseEcosystemModule(value)).toBeNull()
  })
  it('accepts a complete finite 40x40 snapshot', () => {
    expect(parseEcosystemModule(snapshot())?.revision).toBe(2)
  })

  it.each([
    ['wrong dimensions', (value: ReturnType<typeof snapshot>) => { value.spatial.width = 41 }],
    ['short array', (value: ReturnType<typeof snapshot>) => { value.spatial.dynamic.soilMoisture.pop() }],
    ['non-finite value', (value: ReturnType<typeof snapshot>) => { value.spatial.dynamic.biomassKgM2[0] = Infinity }],
    ['out-of-range moisture', (value: ReturnType<typeof snapshot>) => { value.spatial.dynamic.soilMoisture[0] = -1 }],
    ['mismatched static revision', (value: ReturnType<typeof snapshot>) => { value.spatial.static.revision = 3 }],
  ])('rejects %s', (_, mutate) => {
    const value = snapshot()
    mutate(value)
    expect(parseEcosystemModule(value)).toBeNull()
  })

  it('accepts absence for legacy v1 messages', () => {
    expect(parseEcosystemModule(undefined)).toBeNull()
  })
})
