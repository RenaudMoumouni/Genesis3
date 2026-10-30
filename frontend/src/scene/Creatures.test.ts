import * as THREE from 'three'
import { describe, expect, it } from 'vitest'
import type { CreaturePoseSectionSnapshot, CreaturePoseSnapshot } from '../protocol/creatures'
import {
  clipNameForBehavior,
  createCreatures,
  creatureCastsShadow,
  interpolatePose,
} from './Creatures'

function pose(id: string, xM: number, zM: number, headingRad = 0): CreaturePoseSnapshot {
  return {
    id, xM, zM, headingRad, speedMS: 0.025,
    behavior: 'explore', alive: true, deathTick: null,
  }
}

function frame(revision: number, items: CreaturePoseSnapshot[]): CreaturePoseSectionSnapshot {
  return { revision, tickCount: revision * 2, items }
}

describe('creature interpolation and animation mapping', () => {
  it('interpolates metric positions and the shortest heading arc', () => {
    const value = interpolatePose(pose('a', 0, 2, 3), pose('a', 10, 6, -3), 0.5)

    expect(value.xM).toBe(5)
    expect(value.zM).toBe(4)
    expect(Math.abs(value.headingRad)).toBeCloseTo(Math.PI)
  })

  it('snaps when the identity changes or no previous pose exists', () => {
    const current = pose('b', 8, 9, 1)
    expect(interpolatePose(null, current, 0)).toEqual(current)
    expect(interpolatePose(pose('a', 0, 0), current, 0.2)).toEqual(current)
  })

  it('maps only authoritative behavior to the required clips', () => {
    expect(clipNameForBehavior('explore')).toBe('Walk')
    expect(clipNameForBehavior('seek_water')).toBe('Walk')
    expect(clipNameForBehavior('eat')).toBe('Eating')
    expect(clipNameForBehavior('drink')).toBe('Idle_Headlow')
    expect(clipNameForBehavior('rest')).toBe('Idle_2')
    expect(clipNameForBehavior('dead')).toBe('Death')
  })

  it('keeps preset shadow costs distinct', () => {
    expect(creatureCastsShadow(0, 'low')).toBe(false)
    expect(creatureCastsShadow(0, 'medium')).toBe(true)
    expect(creatureCastsShadow(4, 'medium')).toBe(false)
    expect(creatureCastsShadow(9, 'high')).toBe(true)
  })
})

describe('creature renderer lifecycle', () => {
  it('uses terrain altitude, interpolates, freezes while paused, and reconciles rosters', () => {
    const scene = new THREE.Scene()
    const renderer = createCreatures(scene, (x, z) => x + z, null, 'low')
    const first = frame(1, [pose('a', 1, 2)])
    renderer.applySnapshot(null, first, 1)
    renderer.update(0, false)
    const animal = renderer.group.getObjectByName('creature:a')!
    expect(animal.position.toArray()).toEqual([1, 3, 2])

    const second = frame(2, [pose('a', 3, 4)])
    renderer.applySnapshot(first, second, 1)
    renderer.update(0.05, true)
    expect(animal.position.x).toBe(1)
    renderer.update(0.05, false)
    expect(animal.position.x).toBeCloseTo(2)
    expect(animal.position.y).toBeCloseTo(5)

    renderer.applySnapshot(second, frame(3, [pose('b', 8, 9)]), 1)
    renderer.update(0, false)
    expect(renderer.group.getObjectByName('creature:a')).toBeUndefined()
    expect(renderer.group.getObjectByName('creature:b')?.position.x).toBe(8)
  })

  it('creates a recognizable fallback, applies shadows, and disposes idempotently', () => {
    const scene = new THREE.Scene()
    const renderer = createCreatures(scene, () => 0, null, 'high')
    renderer.applySnapshot(null, frame(1, [pose('a', 0, 0)]), 1)
    renderer.update(0, false)
    const animal = renderer.group.getObjectByName('creature:a')!
    const meshes: THREE.Mesh[] = []
    animal.traverse((object) => { if (object instanceof THREE.Mesh) meshes.push(object) })

    expect(meshes.length).toBeGreaterThanOrEqual(5)
    expect(meshes.every((mesh) => mesh.castShadow)).toBe(true)
    renderer.dispose()
    renderer.dispose()
    expect(scene.children).not.toContain(renderer.group)
  })
})
