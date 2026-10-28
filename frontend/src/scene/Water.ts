import * as THREE from 'three'

const WATER_LEVEL = -1.5

export interface WaterResult {
  mesh: THREE.Mesh
  update: (deltaSeconds: number) => void
  dispose: () => void
}

export function createWater(normalSource?: THREE.Texture | null): WaterResult {
  const geo = new THREE.PlaneGeometry(200, 200, 32, 32)
  geo.rotateX(-Math.PI / 2)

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
  })

  const mesh = new THREE.Mesh(geo, mat)
  mesh.position.y = WATER_LEVEL
  mesh.receiveShadow = true

  return {
    mesh,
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
      geo.dispose()
      mat.dispose()
      normalMap?.dispose()
      clearcoatNormalMap?.dispose()
    },
  }
}
