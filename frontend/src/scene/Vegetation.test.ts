import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import {
  configureFoliageMaterial,
  createVegetation,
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

  it('keeps transparent leaf cards dense and double-sided without a destructive cutoff', () => {
    const material = new THREE.MeshStandardMaterial({ transparent: true, alphaTest: 0.25 })
    material.name = 'Jacaranda_Leaves'

    configureFoliageMaterial(material)

    expect(material.side).toBe(THREE.DoubleSide)
    expect(material.alphaTest).toBe(0)
    expect(material.alphaHash).toBe(true)
    expect(material.transparent).toBe(false)
    expect(material.depthWrite).toBe(true)
  })

  it('scales density and view distances monotonically across quality presets', () => {
    const low = getVegetationQuality('low')
    const medium = getVegetationQuality('medium')
    const high = getVegetationQuality('high')

    expect(low.density).toBeLessThan(medium.density)
    expect(medium.density).toBeLessThan(high.density)
    expect(low.treeFarDistance).toBeLessThan(medium.treeFarDistance)
    expect(medium.treeFarDistance).toBeLessThan(high.treeFarDistance)
  })

  it('instantiates every trunk and foliage sub-mesh for each visible tree', () => {
    const geometry = new THREE.BufferGeometry()
    geometry.setAttribute('position', new THREE.Float32BufferAttribute([
      0, 0, 0, 1, 0, 0, 0, 1, 0,
    ], 3))
    const trunkMaterial = new THREE.MeshBasicMaterial()
    const leafMaterial = new THREE.MeshBasicMaterial()
    leafMaterial.name = 'Leaves'
    const model = new THREE.Group()
    model.add(new THREE.Mesh(geometry, trunkMaterial), new THREE.Mesh(geometry, leafMaterial))
    const models = emptyModels()
    models.broadleafNear = model
    const vegetation = createVegetation({
      trees: [{ species: 'broadleaf', x: 0, y: 0, z: 0, rotationY: 0, scale: 1 }],
      grass: [],
      rocks: [],
    }, models)

    vegetation.update(new THREE.PerspectiveCamera())

    const visibleParts = vegetation.group.children
      .filter((child): child is THREE.InstancedMesh => child instanceof THREE.InstancedMesh)
      .filter((mesh) => mesh.count === 1)
    expect(visibleParts).toHaveLength(2)
    vegetation.dispose()
    geometry.dispose()
    trunkMaterial.dispose()
    leafMaterial.dispose()
  })
})
