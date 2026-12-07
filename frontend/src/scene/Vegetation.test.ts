import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import {
  configureFoliageMaterial,
  createVegetation,
  distanceBucket,
  getVegetationQuality,
  selectAssetKey,
  windStrengthFor,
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

  it('bounds visual wind by quality preset', () => {
    expect(windStrengthFor(0, 'high')).toBe(0)
    expect(windStrengthFor(30, 'low')).toBeLessThan(windStrengthFor(30, 'high'))
    expect(windStrengthFor(100, 'high')).toBeLessThanOrEqual(0.35)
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

  it.each([
    { x: 0, width: 40, min: -100, cell: 820 },
    { x: 300, width: 200, min: -500, cell: 20160 },
  ])('uses authoritative aquatic and biomass cells at x=$x', ({ x, width, min, cell }) => {
    const length = width * width
    const camera = new THREE.PerspectiveCamera()
    camera.position.x = x
    const vegetation = createVegetation({
      trees: [{ species: 'broadleaf', x, y: 0, z: 0, rotationY: 0, scale: 1 }],
      grass: [], rocks: [],
    }, null, 'high', { width, height: width, cellSizeM: 5, minX: min, minZ: min })
    const staticSnapshot = {
      revision: 1, biomeId: Array(length).fill(2), waterFraction: Array(length).fill(0),
      shoreInfluence: Array(length).fill(0), fertility: Array(length).fill(0.5),
    }
    const dynamicSnapshot = {
      revision: 1, soilMoisture: Array(length).fill(0.5), biomassKgM2: Array(length).fill(2),
      plantCondition: Array(length).fill(0.8), resourceKg: Array(length).fill(10),
    }
    staticSnapshot.biomeId[cell] = 0
    vegetation.applyEcology(staticSnapshot, dynamicSnapshot)
    vegetation.update(camera)
    const treeMeshes = vegetation.group.children
      .filter((child): child is THREE.InstancedMesh => child instanceof THREE.InstancedMesh)
      .filter((mesh) => mesh.userData.renderCategory === 'trees')
    expect(treeMeshes.every((mesh) => mesh.count === 0)).toBe(true)

    staticSnapshot.biomeId[cell] = 3
    vegetation.applyEcology(staticSnapshot, { ...dynamicSnapshot, revision: 2 })
    vegetation.update(camera)
    expect(treeMeshes.some((mesh) => mesh.count === 1)).toBe(true)
    vegetation.dispose()
  })
})
