import * as THREE from 'three'
import { createSky, type SkyResult, type WeatherVisualState } from './Sky'
import type { DynamicSpatialSnapshot, StaticSpatialSnapshot, WeatherSnapshot } from '../protocol/ecosystem'
import { createTerrain, type TerrainResult } from './Terrain'
import { createVegetation, type VegetationResult } from './Vegetation'
import { createWater, type WaterResult } from './Water'
import { createCameraController, type CameraControllerResult } from './CameraController'
import {
  disposeNatureAssets,
  loadNatureAssets,
  type NatureAssets,
} from './AssetLoader'
import {
  createProceduralVegetationLayout,
  type VegetationLayout,
} from './VegetationLayout'
import { PerformanceMonitor } from './PerformanceMonitor'
import { distanceToDryShore, isAquaticAt } from './WaterBodies'
import { createWeatherEffects } from './WeatherEffects'
import { createCreatures, type CreatureRenderer } from './Creatures'
import type { CreaturePoseSectionSnapshot } from '../protocol/creatures'
import { ECOLOGY_GRID, type SpatialMetadata } from './EcologyTexture'

export type QualityPreset = 'low' | 'medium' | 'high'
export type RenderCategory = 'terrain' | 'trees' | 'grass' | 'rocks' | 'water' | 'creatures'

export type RenderTriangleBreakdown = Record<RenderCategory, number> & { total: number }

export interface EcosystemVisualState {
  spatial?: SpatialMetadata
  dayFraction: number
  paused: boolean
  weather: WeatherSnapshot
  static: StaticSpatialSnapshot
  dynamic: DynamicSpatialSnapshot
  connectionGeneration: number
}

export interface CreatureVisualState {
  previous: CreaturePoseSectionSnapshot | null
  current: CreaturePoseSectionSnapshot
  connectionGeneration: number
  paused: boolean
}

export function qualityPresetFromSearch(search: string): QualityPreset {
  const quality = new URLSearchParams(search).get('quality')
  return quality === 'low' || quality === 'high' ? quality : 'medium'
}

interface QualitySettings {
  shadowMapSize: number
  pixelRatioMax: number
  antialias: boolean
}

const QUALITY: Record<QualityPreset, QualitySettings> = {
  low: { shadowMapSize: 512, pixelRatioMax: 1, antialias: false },
  medium: { shadowMapSize: 1024, pixelRatioMax: 1.25, antialias: true },
  high: { shadowMapSize: 2048, pixelRatioMax: 2, antialias: true },
}

interface ElementObserver {
  observe: (element: Element) => void
  disconnect: () => void
}

type ElementObserverConstructor = new (callback: () => void) => ElementObserver

export function observeElementSize(
  element: Element,
  onResize: () => void,
  Observer: ElementObserverConstructor = ResizeObserver as unknown as ElementObserverConstructor,
): () => void {
  const observer = new Observer(onResize)
  observer.observe(element)
  return () => observer.disconnect()
}

export class SceneManager {
  private renderer: THREE.WebGLRenderer
  private scene: THREE.Scene
  private cam: CameraControllerResult
  private sky: SkyResult
  private terrain: TerrainResult
  private vegetation: VegetationResult
  private water: WaterResult
  private creatures: CreatureRenderer
  private assets: NatureAssets | null = null
  private layout: VegetationLayout
  private quality: QualityPreset
  private stopObservingResize: () => void
  private rafId: number = 0
  private disposed = false
  private lastFrameTime = 0
  private monitor = new PerformanceMonitor()
  private statsOverlay: HTMLPreElement | null = null
  private lastStatsUpdate = 0
  private weatherEffects: ReturnType<typeof createWeatherEffects>
  private paused = false
  private latestVisualState: EcosystemVisualState | null = null
  private latestCreatureState: CreatureVisualState | null = null
  private spatial: SpatialMetadata = ECOLOGY_GRID

  constructor(canvas: HTMLCanvasElement, quality: QualityPreset = 'medium') {
    const q = QUALITY[quality]
    this.quality = quality

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: q.antialias })
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, q.pixelRatioMax))
    this.renderer.setSize(canvas.clientWidth, canvas.clientHeight, false)
    this.renderer.shadowMap.enabled = true
    this.renderer.shadowMap.type = THREE.PCFShadowMap
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping
    this.renderer.toneMappingExposure = 1.08

    if (new URLSearchParams(window.location.search).has('stats')) {
      this.statsOverlay = document.createElement('pre')
      this.statsOverlay.dataset.testid = 'render-stats'
      Object.assign(this.statsOverlay.style, {
        position: 'fixed', left: '12px', bottom: '12px', zIndex: '10',
        margin: '0', padding: '8px 10px', color: '#dfffe0',
        background: '#07120ddd', font: '12px/1.4 monospace', pointerEvents: 'none',
      })
      document.body.append(this.statsOverlay)
    }

    this.scene = new THREE.Scene()
    this.cam = createCameraController(canvas, new URLSearchParams(window.location.search).get('view'))
    this.sky = createSky(this.scene)
    this.weatherEffects = createWeatherEffects(this.scene, this.cam.camera, quality)
    this.sky.light.shadow.mapSize.set(q.shadowMapSize, q.shadowMapSize)

    this.terrain = createTerrain()
    this.scene.add(this.terrain.mesh)

    this.layout = createProceduralVegetationLayout({
      heightAt: this.terrain.heightAt,
      slopeAt: this.terrain.slopeAt,
      isAquaticAt,
      distanceToWater: distanceToDryShore,
    }, 456)
    this.vegetation = createVegetation(this.layout, null, quality)
    this.scene.add(this.vegetation.group)

    this.water = createWater()
    this.scene.add(this.water.group)
    this.creatures = createCreatures(
      this.scene,
      (x, z) => this.terrain.heightAt(x, z),
      null,
      quality,
    )

    void this.installAssets()

    this._onResize = this._onResize.bind(this)
    this.stopObservingResize = observeElementSize(canvas.parentElement ?? canvas, this._onResize)

    this.animate()
  }

  private async installAssets() {
    const assets = await loadNatureAssets(this.renderer)
    if (this.disposed) {
      disposeNatureAssets(assets)
      return
    }
    this.assets = assets
    if (assets.environment) this.sky.setEnvironment(assets.environment)

    const terrain = createTerrain(assets.terrain, this.spatial)
    const water = createWater(assets.terrain.detailNormal)
    const vegetation = createVegetation(this.layout, assets.models, this.quality, this.spatial)
    this.scene.remove(this.terrain.mesh, this.water.group, this.vegetation.group)
    this.terrain.dispose()
    this.water.dispose()
    this.vegetation.dispose()
    this.terrain = terrain
    this.water = water
    this.vegetation = vegetation
    this.creatures.dispose()
    this.creatures = createCreatures(
      this.scene,
      (x, z) => this.terrain.heightAt(x, z),
      assets.creatures.deer,
      this.quality,
    )
    if (this.latestCreatureState) {
      this.creatures.applySnapshot(
        this.latestCreatureState.previous,
        this.latestCreatureState.current,
        this.latestCreatureState.connectionGeneration,
      )
    }
    if (this.latestVisualState) {
      terrain.applyEcology(this.latestVisualState.static, this.latestVisualState.dynamic, this.latestVisualState.connectionGeneration)
      vegetation.applyEcology(this.latestVisualState.static, this.latestVisualState.dynamic)
      vegetation.applyWind(this.latestVisualState.weather.windSpeedMS, this.latestVisualState.weather.windDirectionRad)
    }
    this.scene.add(terrain.mesh, water.group, vegetation.group)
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
    const now = performance.now()
    const deltaSeconds = this.lastFrameTime ? Math.min((now - this.lastFrameTime) / 1000, 0.1) : 0
    this.lastFrameTime = now
    this.cam.update()
    this.vegetation.update(this.cam.camera, deltaSeconds, this.paused)
    this.water.update(deltaSeconds)
    this.weatherEffects.update(deltaSeconds, this.paused)
    this.creatures.update(deltaSeconds, this.paused)
    this.renderer.render(this.scene, this.cam.camera)
    this.monitor.addFrame(now)
    if (this.statsOverlay && now - this.lastStatsUpdate > 500) {
      this.lastStatsUpdate = now
      this.updateStatsOverlay()
    }
  }

  private updateStatsOverlay() {
    const measurement = this.monitor.measure()
    const gl = this.renderer.getContext()
    const debugInfo = gl.getExtension('WEBGL_debug_renderer_info')
    const gpu = debugInfo
      ? String(gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL))
      : 'WebGL renderer hidden'
    const info = this.renderer.info
    const breakdown = measureSceneTriangles(this.scene)
    const canvas = this.renderer.domElement
    this.statsOverlay!.textContent = [
      `FPS ${measurement?.fps ?? 'warming'} | ${measurement?.frameTimeMs ?? '-'} ms`,
      `Calls ${info.render.calls} | Triangles ${info.render.triangles.toLocaleString('en-US')}`,
      `Terrain ${formatTriangles(breakdown.terrain)} | Trees ${formatTriangles(breakdown.trees)}`,
      `Grass ${formatTriangles(breakdown.grass)} | Rocks ${formatTriangles(breakdown.rocks)} | Water ${formatTriangles(breakdown.water)}`,
      `Creatures ${formatTriangles(breakdown.creatures)}`,
      `Geometries ${info.memory.geometries} | Textures ${info.memory.textures}`,
      `Viewport ${canvas.width}x${canvas.height}`,
      `GPU ${gpu}`,
    ].join('\n')
  }

  applySimulationVisualState(state: EcosystemVisualState) {
    const spatial = state.spatial ?? ECOLOGY_GRID
    if (spatial.width !== this.spatial.width || spatial.height !== this.spatial.height
      || spatial.cellSizeM !== this.spatial.cellSizeM || spatial.minX !== this.spatial.minX
      || spatial.minZ !== this.spatial.minZ) {
      this.spatial = spatial
      this.scene.remove(this.terrain.mesh, this.vegetation.group)
      this.terrain.dispose()
      this.vegetation.dispose()
      this.terrain = createTerrain(this.assets?.terrain, spatial)
      this.layout = createProceduralVegetationLayout({
        heightAt: this.terrain.heightAt, slopeAt: this.terrain.slopeAt,
        isAquaticAt, distanceToWater: distanceToDryShore,
      }, 456, spatial)
      this.vegetation = createVegetation(this.layout, this.assets?.models ?? null, this.quality, spatial)
      this.scene.add(this.terrain.mesh, this.vegetation.group)
      const size = Math.max(spatial.width, spatial.height) * spatial.cellSizeM
      this.cam.camera.far = size * 2.5
      this.cam.controls.maxDistance = size * 1.25
      this.cam.camera.updateProjectionMatrix()
    }
    this.latestVisualState = state
    const weather: WeatherVisualState = { ...state.weather, dayFraction: state.dayFraction, paused: state.paused }
    this.sky.applyWeather(weather)
    this.weatherEffects.apply(state.weather, state.connectionGeneration)
    this.paused = state.paused
    this.terrain.applyEcology(state.static, state.dynamic, state.connectionGeneration)
    this.vegetation.applyEcology(state.static, state.dynamic)
    this.vegetation.applyWind(state.weather.windSpeedMS, state.weather.windDirectionRad)
    this.renderer.toneMappingExposure = this.sky.exposure
  }

  applyCreatureVisualState(state: CreatureVisualState) {
    this.latestCreatureState = state
    this.paused = state.paused
    this.creatures.applySnapshot(
      state.previous,
      state.current,
      state.connectionGeneration,
    )
  }

  dispose() {
    this.disposed = true
    cancelAnimationFrame(this.rafId)
    this.stopObservingResize()
    this.cam.dispose()
    this.sky.dispose()
    this.terrain.dispose()
    this.vegetation.dispose()
    this.water.dispose()
    this.weatherEffects.dispose()
    this.creatures.dispose()
    if (this.assets) disposeNatureAssets(this.assets)
    this.statsOverlay?.remove()
    this.renderer.dispose()
  }
}

export function measureSceneTriangles(scene: THREE.Object3D): RenderTriangleBreakdown {
  const result: RenderTriangleBreakdown = {
    terrain: 0,
    trees: 0,
    grass: 0,
    rocks: 0,
    water: 0,
    creatures: 0,
    total: 0,
  }
  scene.traverse((object) => {
    if (!(object instanceof THREE.Mesh) || !isEffectivelyVisible(object)) return
    const category = renderCategoryFor(object)
    if (!category) return
    const position = object.geometry.getAttribute('position')
    const triangles = (object.geometry.index?.count ?? position?.count ?? 0) / 3
    const instances = object instanceof THREE.InstancedMesh ? object.count : 1
    result[category] += triangles * instances
  })
  result.total = result.terrain + result.trees + result.grass + result.rocks
    + result.water + result.creatures
  return result
}

function renderCategoryFor(object: THREE.Object3D): RenderCategory | null {
  let current: THREE.Object3D | null = object
  while (current) {
    const category = current.userData.renderCategory as RenderCategory | undefined
    if (category) return category
    current = current.parent
  }
  return null
}

function isEffectivelyVisible(object: THREE.Object3D): boolean {
  let current: THREE.Object3D | null = object
  while (current) {
    if (!current.visible) return false
    current = current.parent
  }
  return true
}

function formatTriangles(value: number): string {
  return Math.round(value).toLocaleString('en-US')
}
