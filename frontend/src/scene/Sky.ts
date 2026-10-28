import * as THREE from 'three'

export interface SkyResult {
  light: THREE.DirectionalLight
  ambientLight: THREE.HemisphereLight
  setEnvironment: (environment: THREE.Texture) => void
  dispose: () => void
}

export function createSky(scene: THREE.Scene): SkyResult {
  const hemi = new THREE.HemisphereLight(0xa8d8f0, 0x587044, 0.85)
  scene.add(hemi)

  const dir = new THREE.DirectionalLight(0xfff3dc, 1.35)
  dir.position.set(50, 80, 30)
  dir.castShadow = true
  dir.shadow.mapSize.set(2048, 2048)
  dir.shadow.camera.left = -100
  dir.shadow.camera.right = 100
  dir.shadow.camera.top = 100
  dir.shadow.camera.bottom = -100
  dir.shadow.camera.near = 0.5
  dir.shadow.camera.far = 200
  dir.shadow.bias = -0.001
  scene.add(dir)

  scene.background = new THREE.Color(0x87ceeb)
  scene.fog = new THREE.FogExp2(0xc8dce8, 0.004)

  return {
    light: dir,
    ambientLight: hemi,
    setEnvironment(environment) {
      scene.environment = environment
      scene.background = environment
      scene.backgroundBlurriness = 0.08
      scene.environmentIntensity = 0.9
    },
    dispose() {
      scene.remove(hemi)
      scene.remove(dir)
      scene.environment = null
      scene.background = null
      dir.shadow.map?.dispose()
    },
  }
}
