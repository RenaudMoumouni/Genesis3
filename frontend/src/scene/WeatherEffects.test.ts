import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { createWeatherEffects, weatherParticleBudget } from './WeatherEffects'

const rain = {
  revision: 1, regime: 'rain' as const, temperatureC: 12, relativeHumidity: 0.9,
  cloudCover: 0.9, precipitationMmH: 8, windSpeedMS: 7, windDirectionRad: 1,
  stormIntensity: 0.2, lightningEventId: 0,
}

describe('local weather effects', () => {
  it('uses preset-bounded local precipitation particles', () => {
    expect(weatherParticleBudget('low')).toBe(400)
    expect(weatherParticleBudget('medium')).toBe(1000)
    expect(weatherParticleBudget('high')).toBe(2000)

    const scene = new THREE.Scene()
    const camera = new THREE.PerspectiveCamera()
    const effects = createWeatherEffects(scene, camera, 'low')
    effects.apply({ ...rain, precipitationMmH: 0 })
    expect(effects.particleCount).toBe(0)
    effects.apply(rain)
    expect(effects.particleCount).toBeLessThanOrEqual(400)
    effects.dispose()
  })

  it('follows the camera and freezes animation while paused', () => {
    const effects = createWeatherEffects(new THREE.Scene(), new THREE.PerspectiveCamera(), 'medium')
    effects.camera.position.set(20, 5, -10)
    effects.apply(rain)
    effects.update(1, false)
    expect(effects.group.position.x).toBe(20)
    const offset = effects.animationOffset
    effects.update(1, true)
    expect(effects.animationOffset).toBe(offset)
    effects.dispose()
  })

  it('hides clear clouds and fades a radial layer without square edges', () => {
    const effects = createWeatherEffects(new THREE.Scene(), new THREE.PerspectiveCamera(), 'medium')
    effects.apply({ ...rain, cloudCover: 0, precipitationMmH: 0 })
    expect(effects.cloud.visible).toBe(false)
    expect(effects.cloud.geometry).toBeInstanceOf(THREE.CircleGeometry)

    effects.apply({ ...rain, cloudCover: 0.5 })
    expect(effects.cloud.visible).toBe(true)
    const material = effects.cloud.material as THREE.ShaderMaterial
    expect(material.uniforms.opacity.value).toBeCloseTo(0.21)
    expect(material.fragmentShader).toContain('1.0-smoothstep(0.3,0.5')
    effects.dispose()
  })

  it('flashes each lightning event once and disposes owned resources', () => {
    const effects = createWeatherEffects(new THREE.Scene(), new THREE.PerspectiveCamera(), 'high')
    const geometry = effects.rain.geometry
    const material = effects.rain.material as THREE.Material
    const geometryDispose = vi.spyOn(geometry, 'dispose')
    const materialDispose = vi.spyOn(material, 'dispose')
    effects.apply({ ...rain, lightningEventId: 4 }, 1)
    const first = effects.lightning.intensity
    effects.apply({ ...rain, lightningEventId: 4 }, 1)
    expect(effects.lightning.intensity).toBe(first)
    effects.update(1, false)
    effects.apply({ ...rain, lightningEventId: 1 }, 2)
    expect(effects.lightning.intensity).toBeGreaterThan(0)
    effects.dispose()
    expect(geometryDispose).toHaveBeenCalledOnce()
    expect(materialDispose).toHaveBeenCalledOnce()
  })
})
