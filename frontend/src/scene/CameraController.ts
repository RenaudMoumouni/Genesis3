import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'

export interface CameraControllerResult {
  camera: THREE.PerspectiveCamera
  controls: OrbitControls
  update: () => void
  dispose: () => void
}

export interface CameraView {
  position: [number, number, number]
  target: [number, number, number]
}

const CAMERA_VIEWS: Record<string, CameraView> = {
  trees: { position: [10, 11, 32], target: [-20, 4, 5] },
  panorama: { position: [45, 55, 85], target: [-20, 0, -10] },
  lake: { position: [-18, 28, -2], target: [-48, 0.5, -43] },
  pond: { position: [60, 22, 85], target: [79, 0.5, 73] },
  legacy: { position: [-66, 14, -65], target: [-86, -1, -86] },
  waters: { position: [30, 145, 175], target: [-5, 0, -5] },
}

export function cameraViewFor(name: string | null): CameraView {
  return CAMERA_VIEWS[name ?? 'trees'] ?? CAMERA_VIEWS.trees
}

export function createCameraController(
  canvas: HTMLCanvasElement,
  viewName: string | null = 'trees',
): CameraControllerResult {
  const view = cameraViewFor(viewName)
  const camera = new THREE.PerspectiveCamera(60, canvas.clientWidth / canvas.clientHeight, 0.5, 500)
  camera.position.set(...view.position)
  camera.lookAt(...view.target)

  const controls = new OrbitControls(camera, canvas)
  controls.enableDamping = true
  controls.dampingFactor = 0.08
  controls.minDistance = 5
  controls.maxDistance = 250
  controls.maxPolarAngle = Math.PI / 2.1
  controls.target.set(...view.target)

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
