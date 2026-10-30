import * as THREE from 'three'

export interface WeatherVisualState {
  dayFraction: number
  temperatureC: number
  cloudCover: number
  precipitationMmH: number
  windSpeedMS: number
  windDirectionRad: number
  stormIntensity: number
  lightningEventId: number
  paused: boolean
}

export interface WeatherLighting {
  sunIntensity: number
  ambientIntensity: number
  exposure: number
  fogDensity: number
  backgroundIntensity: number
  sunColor: THREE.Color
  fogColor: THREE.Color
  sunPosition: THREE.Vector3
}

export interface SkyResult {
  light: THREE.DirectionalLight
  ambientLight: THREE.HemisphereLight
  readonly exposure: number
  applyWeather: (state: WeatherVisualState) => void
  setEnvironment: (environment: THREE.Texture) => void
  dispose: () => void
}

export function weatherLightingFor(state: WeatherVisualState): WeatherLighting {
  const angle = Math.PI * 2 * (state.dayFraction - 0.25)
  const elevation = Math.sin(angle)
  const daylight = THREE.MathUtils.smoothstep(elevation, -0.12, 0.35)
  const cloudDarkening = 1 - 0.48 * THREE.MathUtils.clamp(state.cloudCover, 0, 1)
  const stormDarkening = 1 - 0.35 * THREE.MathUtils.clamp(state.stormIntensity, 0, 1)
  const warmth = 1 - Math.min(1, Math.abs(elevation) * 2.5)
  return {
    sunIntensity: Math.max(0.02, 1.45 * daylight * cloudDarkening * stormDarkening),
    ambientIntensity: Math.max(0.18, (0.2 + 0.72 * daylight) * (0.85 + 0.15 * cloudDarkening)),
    exposure: THREE.MathUtils.clamp(0.62 + 0.48 * daylight - 0.12 * state.stormIntensity, 0.55, 1.15),
    fogDensity: 0.0035 + state.cloudCover * 0.0015 + state.precipitationMmH * 0.00004,
    backgroundIntensity: 0.08 + daylight * cloudDarkening * 0.92,
    sunColor: new THREE.Color(0xfff2da).lerp(new THREE.Color(0xffa35c), warmth * 0.65),
    fogColor: new THREE.Color(0x17233a).lerp(new THREE.Color(0xc8dce8), daylight * cloudDarkening),
    sunPosition: new THREE.Vector3(Math.cos(angle) * 90, elevation * 90, 35).normalize().multiplyScalar(100),
  }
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

  let exposure = 1.08

  return {
    light: dir,
    ambientLight: hemi,
    get exposure() { return exposure },
    applyWeather(state) {
      if (state.paused) return
      const lighting = weatherLightingFor(state)
      dir.intensity = lighting.sunIntensity
      dir.color.copy(lighting.sunColor)
      dir.position.copy(lighting.sunPosition)
      hemi.intensity = lighting.ambientIntensity
      if (scene.fog instanceof THREE.FogExp2) {
        scene.fog.color.copy(lighting.fogColor)
        scene.fog.density = lighting.fogDensity
      }
      exposure = lighting.exposure
      scene.environmentIntensity = 0.3 + lighting.ambientIntensity * 0.7
      scene.backgroundIntensity = lighting.backgroundIntensity
    },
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
