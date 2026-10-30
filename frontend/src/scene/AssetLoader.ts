import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js'

export const NATURE_ASSET_URLS = {
  models: {
    broadleafNear: '/assets/nature/broadleaf-near.glb',
    broadleafFar: '/assets/nature/broadleaf-far.glb',
    coniferNear: '/assets/nature/conifer-near.glb',
    coniferFar: '/assets/nature/conifer-far.glb',
    grass: '/assets/nature/grass-clumps.glb',
    rocks: '/assets/nature/mossy-rocks.glb',
  },
  creatures: {
    deer: '/assets/creatures/deer.glb',
  },
  terrain: {
    groundColor: '/assets/textures/forest-ground-color.jpg',
    groundNormal: '/assets/textures/forest-ground-normal.jpg',
    groundRoughness: '/assets/textures/forest-ground-roughness.jpg',
    detailColor: '/assets/textures/leafy-grass-color.jpg',
    detailNormal: '/assets/textures/leafy-grass-normal.jpg',
    detailRoughness: '/assets/textures/leafy-grass-roughness.jpg',
  },
  environment: '/assets/environment/kloofendal-partly-cloudy-1k.hdr',
} as const

export type NatureModel = keyof typeof NATURE_ASSET_URLS.models
type TerrainTexture = keyof typeof NATURE_ASSET_URLS.terrain

export interface NatureAssets {
  models: Record<NatureModel, THREE.Group | null>
  terrain: Record<TerrainTexture, THREE.Texture | null>
  environment: THREE.Texture | null
  creatures: { deer: CreatureAsset | null }
}

export interface CreatureAsset {
  scene: THREE.Group
  animations: THREE.AnimationClip[]
}

export async function loadOptional<T>(load: () => Promise<T>, fallback: T): Promise<T> {
  try {
    return await load()
  } catch {
    return fallback
  }
}

export async function loadNatureAssets(renderer: THREE.WebGLRenderer): Promise<NatureAssets> {
  const manager = new THREE.LoadingManager()
  const gltfLoader = new GLTFLoader(manager)
  const textureLoader = new THREE.TextureLoader(manager)
  const hdrLoader = new HDRLoader(manager)
  const anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy())

  const loadModel = (url: string) => loadOptional(
    async () => (await gltfLoader.loadAsync(url)).scene,
    null,
  )
  const loadCreature = (url: string) => loadOptional(
    async () => {
      const gltf = await gltfLoader.loadAsync(url)
      return { scene: gltf.scene, animations: gltf.animations }
    },
    null,
  )
  const loadTexture = async (url: string, color = false) => {
    const texture = await loadOptional(() => textureLoader.loadAsync(url), null)
    if (texture) {
      texture.wrapS = texture.wrapT = THREE.RepeatWrapping
      texture.anisotropy = anisotropy
      if (color) texture.colorSpace = THREE.SRGBColorSpace
    }
    return texture
  }

  const [
    broadleafNear, broadleafFar, coniferNear, coniferFar, grass, rocks,
    groundColor, groundNormal, groundRoughness,
    detailColor, detailNormal, detailRoughness, environment, deer,
  ] = await Promise.all([
    loadModel(NATURE_ASSET_URLS.models.broadleafNear),
    loadModel(NATURE_ASSET_URLS.models.broadleafFar),
    loadModel(NATURE_ASSET_URLS.models.coniferNear),
    loadModel(NATURE_ASSET_URLS.models.coniferFar),
    loadModel(NATURE_ASSET_URLS.models.grass),
    loadModel(NATURE_ASSET_URLS.models.rocks),
    loadTexture(NATURE_ASSET_URLS.terrain.groundColor, true),
    loadTexture(NATURE_ASSET_URLS.terrain.groundNormal),
    loadTexture(NATURE_ASSET_URLS.terrain.groundRoughness),
    loadTexture(NATURE_ASSET_URLS.terrain.detailColor, true),
    loadTexture(NATURE_ASSET_URLS.terrain.detailNormal),
    loadTexture(NATURE_ASSET_URLS.terrain.detailRoughness),
    loadOptional(() => hdrLoader.loadAsync(NATURE_ASSET_URLS.environment), null),
    loadCreature(NATURE_ASSET_URLS.creatures.deer),
  ])

  if (environment) environment.mapping = THREE.EquirectangularReflectionMapping

  return {
    models: { broadleafNear, broadleafFar, coniferNear, coniferFar, grass, rocks },
    terrain: {
      groundColor, groundNormal, groundRoughness,
      detailColor, detailNormal, detailRoughness,
    },
    environment,
    creatures: { deer },
  }
}

const disposedAssets = new WeakSet<NatureAssets>()

export function disposeNatureAssets(assets: NatureAssets): void {
  if (disposedAssets.has(assets)) return
  disposedAssets.add(assets)

  const geometries = new Set<THREE.BufferGeometry>()
  const materials = new Set<THREE.Material>()
  const textures = new Set<THREE.Texture>()

  for (const model of Object.values(assets.models)) {
    model?.traverse((object) => {
      if (!(object instanceof THREE.Mesh)) return
      geometries.add(object.geometry)
      const meshMaterials = Array.isArray(object.material) ? object.material : [object.material]
      for (const material of meshMaterials) {
        materials.add(material)
        for (const value of Object.values(material)) {
          if (value instanceof THREE.Texture) textures.add(value)
        }
      }
    })
  }
  for (const asset of Object.values(assets.creatures)) {
    asset?.scene.traverse((object) => {
      if (!(object instanceof THREE.Mesh)) return
      geometries.add(object.geometry)
      const meshMaterials = Array.isArray(object.material) ? object.material : [object.material]
      for (const material of meshMaterials) {
        materials.add(material)
        for (const value of Object.values(material)) {
          if (value instanceof THREE.Texture) textures.add(value)
        }
      }
    })
  }
  for (const texture of Object.values(assets.terrain)) {
    if (texture) textures.add(texture)
  }
  if (assets.environment) textures.add(assets.environment)

  geometries.forEach((geometry) => geometry.dispose())
  materials.forEach((material) => material.dispose())
  textures.forEach((texture) => texture.dispose())
}
