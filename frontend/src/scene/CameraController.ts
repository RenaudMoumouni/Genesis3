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
  camera.position.set(30, 25, 40)
  camera.lookAt(0, 0, 0)

  const controls = new OrbitControls(camera, canvas)
  controls.enableDamping = true
  controls.dampingFactor = 0.08
  controls.minDistance = 5
  controls.maxDistance = 150
  controls.maxPolarAngle = Math.PI / 2.1
  controls.target.set(0, 0, 0)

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
