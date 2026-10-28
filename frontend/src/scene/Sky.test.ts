import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import { createSky } from './Sky'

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
