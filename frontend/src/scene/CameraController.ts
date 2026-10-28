import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

export interface CameraControllerResult {
  camera: THREE.PerspectiveCamera
  controls: OrbitControls
  update: () => void
  dispose: () => void
}

export function createCameraController(canvas: HTMLCanvasElement): CameraControllerResult {
  const camera = new THREE.PerspectiveCamera(60, canvas.clientWidth / canvas.clientHeight, 0.5, 500)
  camera.position.set(10, 11, 32)
  camera.lookAt(-20, 4, 5)

  const controls = new OrbitControls(camera, canvas)
  controls.enableDamping = true
  controls.dampingFactor = 0.08
  controls.minDistance = 5
  controls.maxDistance = 150
  controls.maxPolarAngle = Math.PI / 2.1
  controls.target.set(-20, 4, 5)

  return {
    camera,
    controls,
    update() {
      controls.update()
    },
    dispose() {
      controls.dispose()
    },
  }
}
