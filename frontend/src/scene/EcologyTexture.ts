import * as THREE from 'three'
import type { DynamicSpatialSnapshot, StaticSpatialSnapshot } from '../protocol/ecosystem'

export interface SpatialMetadata {
  width: number
  height: number
  cellSizeM: number
  minX: number
  minZ: number
}

export const ECOLOGY_GRID: SpatialMetadata = {
  width: 40, height: 40, cellSizeM: 5, minX: -100, minZ: -100,
}

export function cellIndexAt(x: number, z: number, metadata: SpatialMetadata): number | null {
  const column = Math.floor((x - metadata.minX) / metadata.cellSizeM)
  const row = Math.floor((z - metadata.minZ) / metadata.cellSizeM)
  if (column < 0 || row < 0 || column >= metadata.width || row >= metadata.height) return null
  return row * metadata.width + column
}

export function createEcologyTexture(width: number, height: number) {
  const bytes = new Uint8Array(width * height * 4)
  const texture = new THREE.DataTexture(bytes, width, height, THREE.RGBAFormat)
  texture.minFilter = THREE.LinearFilter
  texture.magFilter = THREE.LinearFilter
  texture.generateMipmaps = false
  texture.needsUpdate = true
  let staticRevision = -1
  let dynamicRevision = -1
  let connectionGeneration = -1

  return {
    texture,
    apply(staticSnapshot: StaticSpatialSnapshot, dynamicSnapshot: DynamicSpatialSnapshot, generation = 0) {
      if (generation !== connectionGeneration) {
        connectionGeneration = generation
        staticRevision = -1
        dynamicRevision = -1
      }
      if (staticSnapshot.revision < staticRevision || dynamicSnapshot.revision <= dynamicRevision) return false
      for (let index = 0; index < width * height; index++) {
        bytes[index * 4] = byte(dynamicSnapshot.soilMoisture[index])
        bytes[index * 4 + 1] = byte(dynamicSnapshot.biomassKgM2[index] / 5)
        bytes[index * 4 + 2] = byte(staticSnapshot.biomeId[index] / 3)
        bytes[index * 4 + 3] = byte(dynamicSnapshot.plantCondition[index])
      }
      staticRevision = staticSnapshot.revision
      dynamicRevision = dynamicSnapshot.revision
      texture.needsUpdate = true
      return true
    },
    dispose() { texture.dispose() },
  }
}

function byte(value: number): number {
  return Math.round(THREE.MathUtils.clamp(value, 0, 1) * 255)
}
