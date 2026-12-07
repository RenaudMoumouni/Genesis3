import * as THREE from 'three'
import type { NatureAssets, NatureModel } from './AssetLoader'
import type {
  VegetationInstance,
  VegetationLayout,
  VegetationSpecies,
} from './VegetationLayout'
import type { DynamicSpatialSnapshot, StaticSpatialSnapshot } from '../protocol/ecosystem'
import { cellIndexAt, ECOLOGY_GRID, type SpatialMetadata } from './EcologyTexture'

export type VegetationQualityPreset = 'low' | 'medium' | 'high'

export interface VegetationQuality {
  density: number
  treeNearDistance: number
  treeFarDistance: number
  grassDistance: number
  rockDistance: number
}

const QUALITY: Record<VegetationQualityPreset, VegetationQuality> = {
  low: { density: 0.45, treeNearDistance: 25, treeFarDistance: 85, grassDistance: 35, rockDistance: 55 },
  medium: { density: 0.75, treeNearDistance: 38, treeFarDistance: 120, grassDistance: 55, rockDistance: 80 },
  high: { density: 1, treeNearDistance: 50, treeFarDistance: 150, grassDistance: 75, rockDistance: 110 },
}

export function getVegetationQuality(preset: VegetationQualityPreset): VegetationQuality {
  return QUALITY[preset]
}

export function windStrengthFor(speedMS: number, preset: VegetationQualityPreset): number {
  const maximum = { low: 0.12, medium: 0.22, high: 0.35 }[preset]
  return THREE.MathUtils.clamp(speedMS / 30, 0, 1) * maximum
}

export type DistanceBucket = 'near' | 'far' | 'hidden'

export function distanceBucket(distance: number, quality: VegetationQuality): DistanceBucket {
  if (distance < quality.treeNearDistance) return 'near'
  if (distance < quality.treeFarDistance) return 'far'
  return 'hidden'
}

export function selectAssetKey(
  species: VegetationSpecies,
  level: 'near' | 'far',
  models: NatureAssets['models'],
): NatureModel | null {
  if (species === 'grass') return models.grass ? 'grass' : null
  if (species === 'rock') return models.rocks ? 'rocks' : null
  const preferred = `${species}${level === 'near' ? 'Near' : 'Far'}` as NatureModel
  const fallback = `${species}${level === 'near' ? 'Far' : 'Near'}` as NatureModel
  if (models[preferred]) return preferred
  if (models[fallback]) return fallback
  return null
}

interface InstancePool {
  mesh: THREE.InstancedMesh
}

type VegetationRenderCategory = 'trees' | 'grass' | 'rocks'

export interface VegetationResult {
  group: THREE.Group
  update: (camera: THREE.Camera, deltaSeconds?: number, paused?: boolean) => void
  applyWind: (speedMS: number, directionRad: number) => void
  applyEcology: (staticSnapshot: StaticSpatialSnapshot, dynamicSnapshot: DynamicSpatialSnapshot) => void
  dispose: () => void
}

export function createVegetation(
  layout: VegetationLayout,
  suppliedModels: NatureAssets['models'] | null,
  preset: VegetationQualityPreset = 'medium',
  metadata: SpatialMetadata = ECOLOGY_GRID,
): VegetationResult {
  const quality = QUALITY[preset]
  const group = new THREE.Group()
  const ownedFallbacks: THREE.Group[] = []
  const models = suppliedModels ? { ...suppliedModels } : emptyModels()
  installFallbacks(models, ownedFallbacks)

  const treeInstances = layout.trees.slice(0, Math.ceil(layout.trees.length * quality.density))
  const grassInstances = layout.grass.slice(0, Math.ceil(layout.grass.length * quality.density))
  const rockInstances = layout.rocks.slice(0, Math.ceil(layout.rocks.length * quality.density))
  const broadleafCount = treeInstances.filter((item) => item.species === 'broadleaf').length
  const coniferCount = treeInstances.length - broadleafCount

  const pools = {
    broadleafNear: createPools(models[selectAssetKey('broadleaf', 'near', models)!]!, broadleafCount, true, 'trees'),
    broadleafFar: createPools(models[selectAssetKey('broadleaf', 'far', models)!]!, broadleafCount, false, 'trees'),
    coniferNear: createPools(models[selectAssetKey('conifer', 'near', models)!]!, coniferCount, true, 'trees'),
    coniferFar: createPools(models[selectAssetKey('conifer', 'far', models)!]!, coniferCount, false, 'trees'),
    grass: createPools(models.grass!, grassInstances.length, false, 'grass', true),
    rocks: createPools(models.rocks!, rockInstances.length, false, 'rocks'),
  }
  for (const list of Object.values(pools)) for (const pool of list) group.add(pool.mesh)
  const windUniforms = new Set<WindUniforms>()
  for (const [name, list] of Object.entries(pools)) {
    if (name === 'rocks') continue
    for (const pool of list) {
      const materials = Array.isArray(pool.mesh.material) ? pool.mesh.material : [pool.mesh.material]
      materials.forEach((material) => windUniforms.add(configureWindMaterial(material)))
    }
  }

  const dummy = new THREE.Object3D()
  const counts = new Map<THREE.InstancedMesh, number>()
  const lastCameraPosition = new THREE.Vector3(Number.POSITIVE_INFINITY, 0, 0)
  let staticEcology: StaticSpatialSnapshot | null = null
  let dynamicEcology: DynamicSpatialSnapshot | null = null
  const healthy = new THREE.Color(0x4d8b42)
  const stressed = new THREE.Color(0x88733f)
  const tint = new THREE.Color()

  function place(
    item: VegetationInstance,
    list: InstancePool[],
    index: number,
    scaleMultiplier = 1,
    composite = false,
    condition = 1,
  ) {
    if (!list.length) return
    dummy.position.set(item.x, item.y, item.z)
    dummy.rotation.set(0, item.rotationY, 0)
    dummy.scale.setScalar(item.scale * scaleMultiplier)
    dummy.updateMatrix()
    const selected = composite ? list : [list[index % list.length]]
    for (const pool of selected) {
      const count = counts.get(pool.mesh) ?? 0
      pool.mesh.setMatrixAt(count, dummy.matrix)
      pool.mesh.setColorAt(count, tint.lerpColors(stressed, healthy, condition))
      counts.set(pool.mesh, count + 1)
    }
  }

  function update(camera: THREE.Camera, deltaSeconds = 0, paused = false) {
    if (!paused) windUniforms.forEach((uniforms) => { uniforms.time.value += deltaSeconds })
    if (lastCameraPosition.distanceToSquared(camera.position) < 16) return
    lastCameraPosition.copy(camera.position)
    counts.clear()

    treeInstances.forEach((item, index) => {
      const ecology = ecologyFor(item, 'tree')
      if (!ecology) return
      const distance = Math.hypot(camera.position.x - item.x, camera.position.z - item.z)
      const level = distanceBucket(distance, quality)
      if (level === 'hidden') return
      const list = item.species === 'broadleaf'
        ? pools[level === 'near' ? 'broadleafNear' : 'broadleafFar']
        : pools[level === 'near' ? 'coniferNear' : 'coniferFar']
      const scale = item.species === 'broadleaf'
        ? 0.5
        : 1.1
      place(item, list, index, scale * ecology.scale, true, ecology.condition)
    })
    grassInstances.forEach((item, index) => {
      const ecology = ecologyFor(item, 'grass')
      if (!ecology) return
      if (Math.hypot(camera.position.x - item.x, camera.position.z - item.z) < quality.grassDistance) {
        place(item, pools.grass, index, 5 * ecology.scale, false, ecology.condition)
      }
    })
    rockInstances.forEach((item, index) => {
      if (!ecologyFor(item, 'rock')) return
      if (Math.hypot(camera.position.x - item.x, camera.position.z - item.z) < quality.rockDistance) {
        place(item, pools.rocks, index, 0.65)
      }
    })

    for (const list of Object.values(pools)) {
      for (const pool of list) {
        pool.mesh.count = counts.get(pool.mesh) ?? 0
        pool.mesh.instanceMatrix.needsUpdate = true
        if (pool.mesh.instanceColor) pool.mesh.instanceColor.needsUpdate = true
      }
    }
  }

  function ecologyFor(item: VegetationInstance, kind: 'tree' | 'grass' | 'rock') {
    if (!staticEcology || !dynamicEcology) return { scale: 1, condition: 1 }
    const index = cellIndexAt(item.x, item.z, metadata)
    if (index === null || staticEcology.biomeId[index] === 0) return null
    if (kind === 'rock') return { scale: 1, condition: 1 }
    const biomass = THREE.MathUtils.clamp(dynamicEcology.biomassKgM2[index] / 2.5, 0, 1)
    const condition = dynamicEcology.plantCondition[index]
    const biome = staticEcology.biomeId[index]
    const habitat = kind === 'tree' ? (biome === 3 ? 1 : 0.75) : (biome === 2 ? 1 : 0.7)
    if (biomass * habitat < 0.08) return null
    return { scale: (0.45 + 0.55 * biomass) * habitat, condition }
  }

  return {
    group,
    update,
    applyWind(speedMS, directionRad) {
      const strength = windStrengthFor(speedMS, preset)
      windUniforms.forEach((uniforms) => {
        uniforms.strength.value = strength
        uniforms.direction.value.set(Math.cos(directionRad), Math.sin(directionRad))
      })
    },
    applyEcology(staticSnapshot, dynamicSnapshot) {
      staticEcology = staticSnapshot
      dynamicEcology = dynamicSnapshot
      lastCameraPosition.set(Number.POSITIVE_INFINITY, 0, 0)
    },
    dispose() {
      group.clear()
      for (const fallback of ownedFallbacks) {
        fallback.traverse((object) => {
          if (!(object instanceof THREE.Mesh)) return
          object.geometry.dispose()
          const materials = Array.isArray(object.material) ? object.material : [object.material]
          materials.forEach((material) => material.dispose())
        })
      }
    },
  }
}

interface WindUniforms {
  time: { value: number }
  strength: { value: number }
  direction: { value: THREE.Vector2 }
}

function configureWindMaterial(material: THREE.Material): WindUniforms {
  const existing = material.userData.genesisWind as WindUniforms | undefined
  if (existing) return existing
  const uniforms: WindUniforms = {
    time: { value: 0 }, strength: { value: 0 }, direction: { value: new THREE.Vector2(1, 0) },
  }
  const previous = material.onBeforeCompile
  material.onBeforeCompile = (shader, renderer) => {
    previous.call(material, shader, renderer)
    Object.assign(shader.uniforms, {
      genesisWindTime: uniforms.time,
      genesisWindStrength: uniforms.strength,
      genesisWindDirection: uniforms.direction,
    })
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nuniform float genesisWindTime; uniform float genesisWindStrength; uniform vec2 genesisWindDirection;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nfloat genesisWindWeight = smoothstep(0.0, 3.0, max(position.y, 0.0));\nfloat genesisWindWave = sin(genesisWindTime * 2.0 + position.y * 1.7 + position.x * 0.4);\ntransformed.xz += genesisWindDirection * genesisWindWave * genesisWindStrength * genesisWindWeight;')
  }
  material.userData.genesisWind = uniforms
  material.needsUpdate = true
  return uniforms
}

function createPools(
  source: THREE.Group,
  capacity: number,
  castShadow: boolean,
  category: VegetationRenderCategory,
  doubleSided = false,
): InstancePool[] {
  const variants: THREE.Mesh[] = []
  source.traverse((object) => {
    if (object instanceof THREE.Mesh) variants.push(object)
  })
  return variants.map((sourceMesh) => {
    const materials = Array.isArray(sourceMesh.material) ? sourceMesh.material : [sourceMesh.material]
    for (const material of materials) {
      if (doubleSided) material.side = THREE.DoubleSide
      if (/leaves|twigs|grass/i.test(material.name)) {
        configureFoliageMaterial(material)
      } else {
        material.depthWrite = true
      }
    }
    const mesh = new THREE.InstancedMesh(sourceMesh.geometry, sourceMesh.material, capacity)
    mesh.count = 0
    mesh.castShadow = castShadow
    mesh.receiveShadow = true
    mesh.frustumCulled = false
    mesh.userData.renderCategory = category
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage)
    return { mesh }
  })
}

export function configureFoliageMaterial(material: THREE.Material) {
  material.side = THREE.DoubleSide
  material.alphaTest = 0
  material.alphaHash = true
  material.transparent = false
  material.depthWrite = true
  material.needsUpdate = true
}

function emptyModels(): NatureAssets['models'] {
  return {
    broadleafNear: null,
    broadleafFar: null,
    coniferNear: null,
    coniferFar: null,
    grass: null,
    rocks: null,
  }
}

function installFallbacks(models: NatureAssets['models'], owned: THREE.Group[]) {
  const ensure = (key: NatureModel, species: VegetationSpecies) => {
    if (models[key]) return
    const fallback = createFallback(species)
    models[key] = fallback
    owned.push(fallback)
  }
  if (!models.broadleafNear && !models.broadleafFar) {
    const fallback = createFallback('broadleaf')
    models.broadleafNear = models.broadleafFar = fallback
    owned.push(fallback)
  }
  if (!models.coniferNear && !models.coniferFar) {
    const fallback = createFallback('conifer')
    models.coniferNear = models.coniferFar = fallback
    owned.push(fallback)
  }
  ensure('grass', 'grass')
  ensure('rocks', 'rock')
}

function createFallback(species: VegetationSpecies): THREE.Group {
  const group = new THREE.Group()
  let geometry: THREE.BufferGeometry
  let material: THREE.Material
  if (species === 'grass') {
    geometry = new THREE.ConeGeometry(0.16, 0.6, 3)
    geometry.translate(0, 0.3, 0)
    material = new THREE.MeshStandardMaterial({ color: 0x3f7135 })
  } else if (species === 'rock') {
    geometry = new THREE.DodecahedronGeometry(0.7, 0)
    geometry.scale(1.2, 0.65, 1)
    material = new THREE.MeshStandardMaterial({ color: 0x6d7165, roughness: 1 })
  } else if (species === 'conifer') {
    geometry = new THREE.ConeGeometry(1.1, 4.5, 8)
    geometry.translate(0, 2.25, 0)
    material = new THREE.MeshStandardMaterial({ color: 0x285637, roughness: 0.9 })
  } else {
    geometry = new THREE.IcosahedronGeometry(1.8, 1)
    geometry.translate(0, 3, 0)
    material = new THREE.MeshStandardMaterial({ color: 0x35663b, roughness: 0.9 })
  }
  group.add(new THREE.Mesh(geometry, material))
  return group
}
