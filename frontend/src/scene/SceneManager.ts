import * as THREE from 'three'
import { createSky, type SkyResult } from './Sky'
import { createTerrain, type TerrainResult } from './Terrain'
import { createVegetation, type VegetationResult } from './Vegetation'
import { createWater, type WaterResult } from './Water'
import { createCameraController, type CameraControllerResult } from './CameraController'

export type QualityPreset = 'low' | 'medium' | 'high'

interface QualitySettings {
  shadowMapSize: number
  pixelRatioMax: number
  antialias: boolean
}

const QUALITY: Record<QualityPreset, QualitySettings> = {
  low: { shadowMapSize: 512, pixelRatioMax: 1, antialias: false },
  medium: { shadowMapSize: 1024, pixelRatioMax: 1.5, antialias: true },
  high: { shadowMapSize: 2048, pixelRatioMax: 2, antialias: true },
}

export class SceneManager {
  private renderer: THREE.WebGLRenderer
  private scene: THREE.Scene
  private cam: CameraControllerResult
  private sky: SkyResult
  private terrain: TerrainResult
  private vegetation: VegetationResult
  private water: WaterResult
  private rafId: number = 0
  private disposed = false

  constructor(canvas: HTMLCanvasElement, quality: QualityPreset = 'medium') {
    const q = QUALITY[quality]

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: q.antialias })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, q.pixelRatioMax))
    this.renderer.setSize(canvas.clientWidth, canvas.clientHeight, false)
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.0

    this.scene = new THREE.Scene()
    this.cam = createCameraController(canvas)
    this.sky = createSky(this.scene)
    this.sky.light.shadow.mapSize.set(q.shadowMapSize, q.shadowMapSize)

    this.terrain = createTerrain()
    this.scene.add(this.terrain.mesh)

    this.vegetation = createVegetation(this.terrain.heightAt)
    this.scene.add(this.vegetation.group)

    this.water = createWater()
    this.scene.add(this.water.mesh)

    this._onResize = this._onResize.bind(this)
    window.addEventListener('resize', this._onResize)

    this.animate()
  }

  private _onResize() {
    const canvas = this.renderer.domElement
    const w = canvas.clientWidth
    const h = canvas.clientHeight
    this.renderer.setSize(w, h, false)
    this.cam.camera.aspect = w / h
    this.cam.camera.updateProjectionMatrix()
  }

  private animate() {
    if (this.disposed) return
    this.rafId = requestAnimationFrame(() => this.animate())
    this.cam.update()
    this.renderer.render(this.scene, this.cam.camera)
  }

  dispose() {
    this.disposed = true
    cancelAnimationFrame(this.rafId)
    window.removeEventListener('resize', this._onResize)
    this.cam.dispose()
    this.sky.dispose()
    this.terrain.dispose()
    this.vegetation.dispose()
    this.water.dispose()
    this.renderer.dispose()
  }
}
