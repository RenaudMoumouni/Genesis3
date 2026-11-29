import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { createSky, weatherLightingFor } from './Sky'

describe('temperate valley lighting', () => {
  it('keeps shaded foliage readable without flattening the sun', () => {
    const scene = new THREE.Scene()
    const sky = createSky(scene)

    expect(sky.ambientLight.intensity).toBeCloseTo(0.85)
    expect(sky.light.intensity).toBeCloseTo(1.35)
    expect(sky.light.intensity).toBeGreaterThan(sky.ambientLight.intensity)

    const environment = new THREE.Texture()
    sky.setEnvironment(environment)
    expect(scene.environmentIntensity).toBeCloseTo(0.9)
    sky.dispose()
    environment.dispose()
  })
})

describe('authoritative weather lighting', () => {
  const clear = {
    temperatureC: 15, cloudCover: 0, precipitationMmH: 0, windSpeedMS: 2,
    windDirectionRad: 0, stormIntensity: 0, lightningEventId: 0, paused: false,
  }

  it('maps midnight, sunrise, and noon to bounded natural lighting', () => {
    const midnight = weatherLightingFor({ ...clear, dayFraction: 0 })
    const sunrise = weatherLightingFor({ ...clear, dayFraction: 0.25 })
    const noon = weatherLightingFor({ ...clear, dayFraction: 0.5 })

    expect(midnight.sunIntensity).toBeGreaterThanOrEqual(0.02)
    expect(noon.sunIntensity).toBeGreaterThan(sunrise.sunIntensity)
    expect(noon.ambientIntensity).toBeGreaterThan(midnight.ambientIntensity)
    expect(noon.backgroundIntensity).toBeGreaterThan(midnight.backgroundIntensity)
    expect(noon.exposure).toBeLessThanOrEqual(1.15)
    expect(midnight.exposure).toBeGreaterThanOrEqual(0.55)
  })

  it('darkens storms without producing black shadows', () => {
    const clearNoon = weatherLightingFor({ ...clear, dayFraction: 0.5 })
    const storm = weatherLightingFor({ ...clear, dayFraction: 0.5, cloudCover: 1, stormIntensity: 1 })
    expect(storm.sunIntensity).toBeLessThan(clearNoon.sunIntensity)
    expect(storm.ambientIntensity).toBeGreaterThanOrEqual(0.18)
    expect(storm.fogDensity).toBeGreaterThan(clearNoon.fogDensity)
  })

  it('applies an authoritative paused snapshot without advancing animation', () => {
    const scene = new THREE.Scene()
    const sky = createSky(scene)
    sky.applyWeather({ ...clear, dayFraction: 0.5 })
    const intensity = sky.light.intensity
    sky.applyWeather({ ...clear, dayFraction: 0, paused: true })
    expect(sky.light.intensity).not.toBe(intensity)
    const pausedIntensity = sky.light.intensity
    sky.applyWeather({ ...clear, dayFraction: 0, paused: true })
    expect(sky.light.intensity).toBe(pausedIntensity)
    sky.dispose()
  })
})
