import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import {
  measureSceneTriangles,
  observeElementSize,
  qualityPresetFromSearch,
} from './SceneManager'

describe('viewport resize observation', () => {
  it('observes the canvas container and disconnects cleanly', () => {
    const observe = vi.fn()
    const disconnect = vi.fn()
    const Observer = class {
      observe = observe
      disconnect = disconnect
    }
    const element = {} as Element
    const stop = observeElementSize(element, vi.fn(), Observer)

    expect(observe).toHaveBeenCalledWith(element)
    stop()
    expect(disconnect).toHaveBeenCalledOnce()
  })
})

describe('render triangle breakdown', () => {
  it('counts indexed meshes and visible instances by render category', () => {
    const scene = new THREE.Scene()
    const triangle = new THREE.BufferGeometry()
    triangle.setAttribute('position', new THREE.Float32BufferAttribute([
      0, 0, 0, 1, 0, 0, 0, 1, 0,
    ], 3))
    const material = new THREE.MeshBasicMaterial()
    const terrain = new THREE.Mesh(triangle, material)
    terrain.userData.renderCategory = 'terrain'
    const trees = new THREE.InstancedMesh(triangle, material, 4)
    trees.count = 3
    trees.userData.renderCategory = 'trees'
    scene.add(terrain, trees)

    expect(measureSceneTriangles(scene)).toEqual({
      terrain: 1,
      trees: 3,
      grass: 0,
      rocks: 0,
      water: 0,
      creatures: 0,
      total: 4,
    })
    triangle.dispose()
    material.dispose()
  })
})

describe('quality preset selection', () => {
  it('accepts known presets and falls back safely to medium', () => {
    expect(qualityPresetFromSearch('?quality=low')).toBe('low')
    expect(qualityPresetFromSearch('?quality=high')).toBe('high')
    expect(qualityPresetFromSearch('?quality=ultra')).toBe('medium')
    expect(qualityPresetFromSearch('')).toBe('medium')
  })
})
