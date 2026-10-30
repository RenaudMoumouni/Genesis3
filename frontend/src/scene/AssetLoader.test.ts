import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import {
  NATURE_ASSET_URLS,
  disposeNatureAssets,
  loadOptional,
  type NatureAssets,
} from './AssetLoader'

describe('nature asset loading', () => {
  it('has a complete, unique public URL manifest', () => {
    const urls = [
      ...Object.values(NATURE_ASSET_URLS.models),
      ...Object.values(NATURE_ASSET_URLS.creatures),
      ...Object.values(NATURE_ASSET_URLS.terrain),
      NATURE_ASSET_URLS.environment,
    ]

    expect(Object.keys(NATURE_ASSET_URLS.models)).toEqual([
      'broadleafNear', 'broadleafFar', 'coniferNear',
      'coniferFar', 'grass', 'rocks',
    ])
    expect(Object.keys(NATURE_ASSET_URLS.terrain)).toHaveLength(6)
    expect(NATURE_ASSET_URLS.creatures.deer).toBe('/assets/creatures/deer.glb')
    expect(new Set(urls).size).toBe(urls.length)
    expect(urls.every((url) => url.startsWith('/assets/'))).toBe(true)
  })

  it('uses the provided fallback when an optional load fails', async () => {
    const fallback = { name: 'fallback' }

    await expect(loadOptional(() => Promise.reject(new Error('offline')), fallback))
      .resolves.toBe(fallback)
  })

  it('disposes shared Three.js resources only once', () => {
    const texture = new THREE.Texture()
    const geometry = new THREE.BoxGeometry()
    const material = new THREE.MeshStandardMaterial({ map: texture })
    const group = new THREE.Group().add(new THREE.Mesh(geometry, material))
    const textureDispose = vi.spyOn(texture, 'dispose')
    const geometryDispose = vi.spyOn(geometry, 'dispose')
    const materialDispose = vi.spyOn(material, 'dispose')
    const assets = {
      models: {
        broadleafNear: group,
        broadleafFar: group,
        coniferNear: null,
        coniferFar: null,
        grass: null,
        rocks: null,
      },
      terrain: {
        groundColor: texture,
        groundNormal: null,
        groundRoughness: null,
        detailColor: null,
        detailNormal: null,
        detailRoughness: null,
      },
      environment: texture,
      creatures: { deer: { scene: group, animations: [] } },
    } satisfies NatureAssets

    disposeNatureAssets(assets)
    disposeNatureAssets(assets)

    expect(textureDispose).toHaveBeenCalledTimes(1)
    expect(geometryDispose).toHaveBeenCalledTimes(1)
    expect(materialDispose).toHaveBeenCalledTimes(1)
  })
})
