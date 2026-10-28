import * as THREE from 'three'

const WATER_LEVEL = -1.5

export interface WaterResult {
  mesh: THREE.Mesh
  dispose: () => void
}

export function createWater(): WaterResult {
  const geo = new THREE.PlaneGeometry(200, 200)
  geo.rotateX(-Math.PI / 2)

  const mat = new THREE.MeshStandardMaterial({
    color: 0x1a6b8a,
    transparent: true,
    opacity: 0.6,
    roughness: 0.1,
    metalness: 0.3,
  })

  const mesh = new THREE.Mesh(geo, mat)
  mesh.position.y = WATER_LEVEL
  mesh.receiveShadow = true

  return {
    mesh,
    dispose() {
      geo.dispose()
      mat.dispose()
    },
  }
}
