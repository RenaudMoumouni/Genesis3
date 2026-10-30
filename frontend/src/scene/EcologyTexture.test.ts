import { describe, expect, it } from 'vitest'
import type { DynamicSpatialSnapshot, StaticSpatialSnapshot } from '../protocol/ecosystem'
import { cellIndexAt, createEcologyTexture } from './EcologyTexture'

const metadata = { width: 40, height: 40, cellSizeM: 5, minX: -100, minZ: -100 }

function snapshots(revision: number): [StaticSpatialSnapshot, DynamicSpatialSnapshot] {
  return [{
    revision: 1, biomeId: Array(1600).fill(2), waterFraction: Array(1600).fill(0),
    shoreInfluence: Array(1600).fill(0), fertility: Array(1600).fill(0.5),
  }, {
    revision, soilMoisture: Array(1600).fill(0.5), biomassKgM2: Array(1600).fill(2),
    plantCondition: Array(1600).fill(0.75), resourceKg: Array(1600).fill(10),
  }]
}

describe('ecology grid texture', () => {
  it('maps world coordinates to row-major canonical cells', () => {
    expect(cellIndexAt(-100, -100, metadata)).toBe(0)
    expect(cellIndexAt(0, 0, metadata)).toBe(820)
    expect(cellIndexAt(99.99, 99.99, metadata)).toBe(1599)
    expect(cellIndexAt(100, 0, metadata)).toBeNull()
  })

  it('encodes bounded fields and ignores older dynamic revisions', () => {
    const result = createEcologyTexture(40, 40)
    const [staticSnapshot, dynamic] = snapshots(2)
    expect(result.apply(staticSnapshot, dynamic)).toBe(true)
    const bytes = result.texture.image.data as Uint8Array
    expect([...bytes.slice(0, 4)]).toEqual([128, 102, 170, 191])
    expect(result.apply(staticSnapshot, { ...dynamic, revision: 1, soilMoisture: Array(1600).fill(1) })).toBe(false)
    expect(bytes[0]).toBe(128)
    result.dispose()
  })

  it('accepts lower revisions after a new connection generation', () => {
    const result = createEcologyTexture(40, 40)
    const [staticSnapshot, dynamic] = snapshots(8)
    expect(result.apply(staticSnapshot, dynamic, 1)).toBe(true)
    expect(result.apply({ ...staticSnapshot, revision: 1 }, { ...dynamic, revision: 1 }, 2)).toBe(true)
    result.dispose()
  })
})
