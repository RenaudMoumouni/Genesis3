import * as THREE from 'three'
import { describe, expect, it, vi } from 'vitest'
import { createWater } from './Water'
import { WATER_BODIES } from './WaterBodies'

describe('polygonal water rendering', () => {
  it('creates one exact-contour surface per canonical water body', () => {
    const water = createWater()
    const meshes = water.group.children.filter((child): child is THREE.Mesh => child instanceof THREE.Mesh)

    expect(meshes).toHaveLength(3)
    expect(meshes.map((mesh) => mesh.name)).toEqual(WATER_BODIES.map(({ id }) => `water:${id}`))
    expect(meshes.map((mesh) => mesh.position.y)).toEqual(
      WATER_BODIES.map(({ surfaceElevationM }) => surfaceElevationM),
    )
    expect(meshes.every((mesh) => mesh.geometry.type === 'ShapeGeometry')).toBe(true)
    expect(meshes.every((mesh) => mesh.geometry.getAttribute('position').count >= 5)).toBe(true)
    expect(new Set(meshes.map((mesh) => mesh.material)).size).toBe(1)
    water.dispose()
  })

  it('animates surface normals without mirror reflections', () => {
    const source = new THREE.Texture()
    const water = createWater(source)
    const mesh = water.group.children[0] as THREE.Mesh
    const material = mesh.material as THREE.MeshPhysicalMaterial
    const before = material.normalMap!.offset.clone()

    water.update(1)

    expect(material.normalMap!.offset.equals(before)).toBe(false)
    expect(material.envMapIntensity).toBeLessThanOrEqual(1)
    water.dispose()
    source.dispose()
  })

  it('disposes owned geometries, material, and cloned textures', () => {
    const water = createWater(new THREE.Texture())
    const meshes = water.group.children as THREE.Mesh[]
    const material = meshes[0].material as THREE.MeshPhysicalMaterial
    const geometryDisposals = meshes.map(() => vi.fn())
    const materialDisposed = vi.fn()
    const normalDisposed = vi.fn()
    const clearcoatDisposed = vi.fn()
    meshes.forEach((mesh, index) => mesh.geometry.addEventListener('dispose', geometryDisposals[index]))
    material.addEventListener('dispose', materialDisposed)
    material.normalMap!.addEventListener('dispose', normalDisposed)
    material.clearcoatNormalMap!.addEventListener('dispose', clearcoatDisposed)

    water.dispose()

    expect(geometryDisposals.every((listener) => listener.mock.calls.length === 1)).toBe(true)
    expect(materialDisposed).toHaveBeenCalledOnce()
    expect(normalDisposed).toHaveBeenCalledOnce()
    expect(clearcoatDisposed).toHaveBeenCalledOnce()
  })
})
