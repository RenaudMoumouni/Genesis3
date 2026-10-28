import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import {
  distanceBucket,
  getVegetationQuality,
  selectAssetKey,
} from './Vegetation'
import type { NatureAssets } from './AssetLoader'

const emptyModels = (): NatureAssets['models'] => ({
  broadleafNear: null,
  broadleafFar: null,
  coniferNear: null,
  coniferFar: null,
  grass: null,
  rocks: null,
})

describe('vegetation render policy', () => {
  it('uses stable density and distance budgets for medium quality', () => {
    expect(getVegetationQuality('medium')).toEqual({
      density: 0.75,
      treeNearDistance: 38,
      treeFarDistance: 120,
      grassDistance: 55,
      rockDistance: 80,
    })
  })

  it('places exact distance boundaries in the cheaper bucket', () => {
    const quality = getVegetationQuality('medium')

    expect(distanceBucket(37.99, quality)).toBe('near')
    expect(distanceBucket(38, quality)).toBe('far')
    expect(distanceBucket(119.99, quality)).toBe('far')
    expect(distanceBucket(120, quality)).toBe('hidden')
  })

  it('falls back to the other tree level without crossing species', () => {
    const models = emptyModels()
    models.broadleafFar = new THREE.Group()

    expect(selectAssetKey('broadleaf', 'near', models)).toBe('broadleafFar')
    expect(selectAssetKey('conifer', 'near', models)).toBeNull()
    expect(selectAssetKey('grass', 'near', models)).toBeNull()
  })
})
