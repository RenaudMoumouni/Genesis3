import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import type { EcosystemModuleSnapshot } from '../protocol/ecosystem'
import { useEcosystemStore } from './ecosystem'

function compact(revision: number): EcosystemModuleSnapshot {
  return {
    schema: 1,
    revision,
    weather: {
      revision, regime: 'clear', temperatureC: 15, relativeHumidity: 0.5,
      cloudCover: 0.2, precipitationMmH: 0, windSpeedMS: 2,
      windDirectionRad: 0, stormIntensity: 0, lightningEventId: 0,
    },
    summary: {
      revision, dayIndex: 0, lastTick: revision, meanSoilMoisture: 0.5,
      minSoilMoisture: 0.2, maxSoilMoisture: 1, totalBiomassKg: 10,
      stressedCellCount: 0, resourceRichCellCount: 0,
      biomeCellCounts: { aquatic: 1, riparian: 1, meadow: 1, woodland: 1 },
    },
  }
}

function full(revision: number, staticRevision = 1): EcosystemModuleSnapshot {
  const value = compact(revision)
  value.spatial = {
    staticRevision, width: 40, height: 40, cellSizeM: 5, minX: -100, minZ: -100,
    static: {
      revision: staticRevision, biomeId: Array(1600).fill(2), waterFraction: Array(1600).fill(0),
      shoreInfluence: Array(1600).fill(0), fertility: Array(1600).fill(0.5),
    },
    dynamic: {
      revision, soilMoisture: Array(1600).fill(0.5), biomassKgM2: Array(1600).fill(1),
      plantCondition: Array(1600).fill(0.8), resourceKg: Array(1600).fill(5),
    },
  }
  return value
}

describe('ecosystem store', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('retains world geometry through compact messages and clears it on reconnect', () => {
    const store = useEcosystemStore()
    const snapshot = full(5)
    snapshot.spatial!.width = 200
    snapshot.spatial!.height = 200
    snapshot.spatial!.minX = -500
    snapshot.spatial!.minZ = -500
    store.applySnapshot(snapshot)
    store.applySnapshot(compact(6))
    expect(store.visualState?.spatial).toEqual({ width: 200, height: 200, cellSizeM: 5, minX: -500, minZ: -500 })
    store.beginConnection()
    expect(store.visualState).toBeNull()
  })

  it('ignores stale revisions but retains spatial arrays on compact updates', () => {
    const store = useEcosystemStore()
    store.applySnapshot(full(5))
    store.applySnapshot(compact(6))
    store.applySnapshot(compact(4))

    expect(store.revision).toBe(6)
    expect(store.visualState?.dynamic.revision).toBe(5)
    expect(store.visualState?.static.revision).toBe(1)
  })

  it('accepts lower coherent revisions after a new connection', () => {
    const store = useEcosystemStore()
    store.applySnapshot(full(8, 3))
    store.beginConnection()
    store.applySnapshot(full(1, 1))

    expect(store.revision).toBe(1)
    expect(store.visualState?.static.revision).toBe(1)
    expect(store.visualState?.connectionGeneration).toBe(1)
  })

  it('does not mix stale geometry with the current arrays', () => {
    const store = useEcosystemStore()
    store.applySnapshot(full(8))
    const stale = full(7, 2)
    stale.spatial!.width = 200
    stale.spatial!.static!.biomeId = Array(40000).fill(3)
    store.applySnapshot(stale)
    expect(store.visualState?.static.biomeId.length).toBe(1600)
  })
})
