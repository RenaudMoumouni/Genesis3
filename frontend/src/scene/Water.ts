import * as THREE from 'three'
import { WATER_BODIES } from './WaterBodies'

export interface WaterResult {
  group: THREE.Group
  update: (deltaSeconds: number) => void
  dispose: () => void
}

export function createWater(normalSource?: THREE.Texture | null): WaterResult {
  const normalMap = normalSource?.clone() ?? null
  const clearcoatNormalMap = normalSource?.clone() ?? null
  for (const texture of [normalMap, clearcoatNormalMap]) {
    if (!texture) continue
    texture.wrapS = texture.wrapT = THREE.RepeatWrapping
    texture.repeat.set(10, 10)
    texture.needsUpdate = true
  }

  const mat = new THREE.MeshPhysicalMaterial({
    color: 0x2b7183,
    transparent: true,
    opacity: 0.72,
    roughness: 0.2,
    metalness: 0.05,
    transmission: 0.12,
    clearcoat: 0.65,
    clearcoatRoughness: 0.18,
    normalMap,
    normalScale: new THREE.Vector2(0.18, 0.18),
    clearcoatNormalMap,
    clearcoatNormalScale: new THREE.Vector2(0.12, 0.12),
    depthWrite: false,
    envMapIntensity: 0.9,
  })

  const group = new THREE.Group()
  group.name = 'water-bodies'
  group.userData.renderCategory = 'water'
  const geometries: THREE.ShapeGeometry[] = []
  for (const body of WATER_BODIES) {
    const points = body.contour.map(([x, z]) => new THREE.Vector2(x, -z))
    const geo = new THREE.ShapeGeometry(new THREE.Shape(points))
    geo.rotateX(-Math.PI / 2)
    const mesh = new THREE.Mesh(geo, mat)
    mesh.name = `water:${body.id}`
    mesh.position.y = body.surfaceElevationM
    mesh.userData.renderCategory = 'water'
    group.add(mesh)
    geometries.push(geo)
  }

  return {
    group,
    update(deltaSeconds) {
      if (normalMap) {
        normalMap.offset.x = (normalMap.offset.x + deltaSeconds * 0.008) % 1
        normalMap.offset.y = (normalMap.offset.y + deltaSeconds * 0.004) % 1
      }
      if (clearcoatNormalMap) {
        clearcoatNormalMap.offset.x = (clearcoatNormalMap.offset.x - deltaSeconds * 0.005) % 1
        clearcoatNormalMap.offset.y = (clearcoatNormalMap.offset.y + deltaSeconds * 0.009) % 1
      }
    },
    dispose() {
      group.clear()
      geometries.forEach((geometry) => geometry.dispose())
      mat.dispose()
      normalMap?.dispose()
      clearcoatNormalMap?.dispose()
    },
  }
}
