import * as THREE from 'three'
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js'
import type {
  CreatureBehavior,
  CreaturePoseSectionSnapshot,
  CreaturePoseSnapshot,
} from '../protocol/creatures'
import type { CreatureAsset } from './AssetLoader'
import type { QualityPreset } from './SceneManager'

interface CreatureInstance {
  root: THREE.Group
  mixer: THREE.AnimationMixer | null
  clipName: string | null
}

export interface CreatureRenderer {
  group: THREE.Group
  applySnapshot: (
    previous: CreaturePoseSectionSnapshot | null,
    current: CreaturePoseSectionSnapshot,
    connectionGeneration: number,
  ) => void
  update: (deltaSeconds: number, paused: boolean) => void
  dispose: () => void
}

export function interpolatePose(
  previous: CreaturePoseSnapshot | null,
  current: CreaturePoseSnapshot,
  alpha: number,
): CreaturePoseSnapshot {
  if (!previous || previous.id !== current.id) return current
  const t = THREE.MathUtils.clamp(alpha, 0, 1)
  const headingDelta = Math.atan2(
    Math.sin(current.headingRad - previous.headingRad),
    Math.cos(current.headingRad - previous.headingRad),
  )
  return {
    ...current,
    xM: THREE.MathUtils.lerp(previous.xM, current.xM, t),
    zM: THREE.MathUtils.lerp(previous.zM, current.zM, t),
    headingRad: previous.headingRad + headingDelta * t,
  }
}

export function clipNameForBehavior(behavior: CreatureBehavior): string {
  if (behavior === 'explore' || behavior === 'seek_food' || behavior === 'seek_water') return 'Walk'
  if (behavior === 'eat') return 'Eating'
  if (behavior === 'drink') return 'Idle_Headlow'
  if (behavior === 'rest') return 'Idle_2'
  if (behavior === 'dead') return 'Death'
  return 'Idle'
}

export function creatureCastsShadow(index: number, quality: QualityPreset): boolean {
  return quality === 'high' || quality === 'medium' && index < 4
}

export function createCreatures(
  scene: THREE.Scene,
  terrainHeightAt: (x: number, z: number) => number,
  asset: CreatureAsset | null,
  quality: QualityPreset,
): CreatureRenderer {
  const group = new THREE.Group()
  group.name = 'creatures'
  group.userData.renderCategory = 'creatures'
  scene.add(group)

  const fallback = asset ? null : createFallbackPrototype()
  const clips = new Map(asset?.animations.map((clip) => [clip.name, clip]) ?? [])
  const instances = new Map<string, CreatureInstance>()
  let previousById = new Map<string, CreaturePoseSnapshot>()
  let current: CreaturePoseSectionSnapshot | null = null
  let generation = -1
  let interpolationSeconds = 0
  let disposed = false

  function applySnapshot(
    previous: CreaturePoseSectionSnapshot | null,
    next: CreaturePoseSectionSnapshot,
    connectionGeneration: number,
  ) {
    if (disposed || current?.revision === next.revision) return
    previousById = connectionGeneration === generation
      ? new Map((previous?.items ?? []).map((pose) => [pose.id, pose]))
      : new Map()
    generation = connectionGeneration
    current = next
    interpolationSeconds = previousById.size ? 0 : 0.1

    const liveIds = new Set(next.items.map((pose) => pose.id))
    for (const [id, instance] of instances) {
      if (liveIds.has(id)) continue
      removeInstance(instance)
      instances.delete(id)
    }
    next.items.forEach((pose, index) => {
      let instance = instances.get(pose.id)
      if (!instance) {
        const root = asset
          ? cloneSkinned(asset.scene) as THREE.Group
          : fallback!.clone(true)
        root.name = `creature:${pose.id}`
        if (asset) root.scale.setScalar(0.3)
        root.traverse((object) => {
          if (!(object instanceof THREE.Mesh)) return
          object.castShadow = creatureCastsShadow(index, quality)
          object.receiveShadow = true
        })
        instance = {
          root,
          mixer: asset ? new THREE.AnimationMixer(root) : null,
          clipName: null,
        }
        instances.set(pose.id, instance)
        group.add(root)
      }
      applyAnimation(instance, pose.behavior)
    })
  }

  function update(deltaSeconds: number, paused: boolean) {
    if (disposed || !current) return
    if (!paused) interpolationSeconds = Math.min(0.1, interpolationSeconds + deltaSeconds)
    const alpha = interpolationSeconds / 0.1
    for (const pose of current.items) {
      const instance = instances.get(pose.id)
      if (!instance) continue
      const rendered = interpolatePose(previousById.get(pose.id) ?? null, pose, alpha)
      instance.root.position.set(
        rendered.xM,
        terrainHeightAt(rendered.xM, rendered.zM),
        rendered.zM,
      )
      instance.root.rotation.y = rendered.headingRad
      if (!paused) instance.mixer?.update(deltaSeconds)
    }
  }

  function applyAnimation(instance: CreatureInstance, behavior: CreatureBehavior) {
    if (!instance.mixer) return
    const requested = clipNameForBehavior(behavior)
    const clip = clips.get(requested) ?? clips.get('Idle')
    if (!clip || instance.clipName === clip.name) return
    instance.mixer.stopAllAction()
    const action = instance.mixer.clipAction(clip).reset()
    if (requested === 'Death') {
      action.setLoop(THREE.LoopOnce, 1)
      action.clampWhenFinished = true
    }
    action.play()
    instance.clipName = clip.name
  }

  function removeInstance(instance: CreatureInstance) {
    instance.mixer?.stopAllAction()
    instance.mixer?.uncacheRoot(instance.root)
    instance.root.removeFromParent()
  }

  function dispose() {
    if (disposed) return
    disposed = true
    for (const instance of instances.values()) removeInstance(instance)
    instances.clear()
    group.removeFromParent()
    if (fallback) disposeObjectResources(fallback)
  }

  return { group, applySnapshot, update, dispose }
}

function createFallbackPrototype(): THREE.Group {
  const group = new THREE.Group()
  const material = new THREE.MeshStandardMaterial({ color: 0x9a6a3a, roughness: 0.9 })
  const body = new THREE.Mesh(new THREE.CapsuleGeometry(0.28, 0.65, 4, 8), material)
  body.rotation.z = Math.PI / 2
  body.position.y = 0.75
  group.add(body)
  const head = new THREE.Mesh(new THREE.ConeGeometry(0.2, 0.45, 8), material)
  head.rotation.x = Math.PI / 2
  head.position.set(0, 0.92, 0.65)
  group.add(head)
  const legGeometry = new THREE.CylinderGeometry(0.045, 0.055, 0.7, 6)
  for (const x of [-0.2, 0.2]) {
    for (const z of [-0.3, 0.3]) {
      const leg = new THREE.Mesh(legGeometry, material)
      leg.position.set(x, 0.35, z)
      group.add(leg)
    }
  }
  return group
}

function disposeObjectResources(root: THREE.Object3D) {
  const geometries = new Set<THREE.BufferGeometry>()
  const materials = new Set<THREE.Material>()
  root.traverse((object) => {
    if (!(object instanceof THREE.Mesh)) return
    geometries.add(object.geometry)
    for (const material of Array.isArray(object.material) ? object.material : [object.material]) {
      materials.add(material)
    }
  })
  geometries.forEach((geometry) => geometry.dispose())
  materials.forEach((material) => material.dispose())
}
