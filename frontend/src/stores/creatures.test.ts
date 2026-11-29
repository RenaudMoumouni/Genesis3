import { beforeEach, describe, expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import type { CreatureModuleSnapshot } from '../protocol/creatures'
import { useCreatureStore } from './creatures'

function poses(revision: number, ids = ['herbivore-0001']): CreatureModuleSnapshot {
  return {
    schema: 1,
    revision,
    poseRevision: revision,
    statusRevision: revision,
    poses: {
      revision,
      tickCount: revision * 2,
      items: ids.map((id, index) => ({
        id, xM: revision + index, zM: 2, headingRad: 0, speedMS: 0,
        behavior: 'idle', alive: true, deathTick: null,
      })),
    },
  }
}

function status(revision: number): CreatureModuleSnapshot {
  return {
    schema: 1,
    revision,
    poseRevision: revision,
    statusRevision: revision,
    status: {
      revision,
      tickCount: revision * 2,
      items: [{
        id: 'herbivore-0001', energy: 0.8, hydration: 0.7, stamina: 0.6,
        health: 1, hunger: 0.2, thirst: 0.3, consumedFoodKg: 0,
      }],
    },
    summary: {
      revision, populationCount: 1, aliveCount: 1, deadCount: 0,
      totalFoodKg: 0, totalDistanceM: 0, successfulDrinks: 0,
      failedPlans: 0, stuckDetections: 0, behaviorSeconds: {},
    },
  }
}

describe('creature store', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('keeps previous and current complete pose frames and ignores duplicate or stale revisions', () => {
    const store = useCreatureStore()
    store.applySnapshot(poses(2))
    store.applySnapshot(poses(3, ['herbivore-0001', 'herbivore-0002']))
    store.applySnapshot(poses(3, ['ignored']))
    store.applySnapshot(poses(1, ['stale']))

    expect(store.previousPoses?.revision).toBe(2)
    expect(store.currentPoses?.revision).toBe(3)
    expect(store.currentPoses?.items.map((item) => item.id)).toEqual([
      'herbivore-0001', 'herbivore-0002',
    ])
  })

  it('updates status independently and rejects duplicate revisions', () => {
    const store = useCreatureStore()
    store.applySnapshot(status(4))
    const first = store.statusById.get('herbivore-0001')
    const duplicate = status(4)
    duplicate.status!.items[0].energy = 0.1
    store.applySnapshot(duplicate)

    expect(store.statusById.get('herbivore-0001')).toBe(first)
    expect(store.summary?.revision).toBe(4)
  })

  it('clears selection when a complete pose roster removes it', () => {
    const store = useCreatureStore()
    store.applySnapshot(poses(1, ['herbivore-0001', 'herbivore-0002']))
    store.selectCreature('herbivore-0002')
    store.applySnapshot(poses(2, ['herbivore-0001']))

    expect(store.selectedId).toBeNull()
  })

  it('retains selection when the individual dies but remains in the roster', () => {
    const store = useCreatureStore()
    store.applySnapshot(poses(1))
    store.selectCreature('herbivore-0001')
    const dead = poses(2)
    Object.assign(dead.poses!.items[0], {
      alive: false, behavior: 'dead', deathTick: 2,
    })

    store.applySnapshot(dead)

    expect(store.selectedId).toBe('herbivore-0001')
  })

  it('resets all revisions and selection for a new connection', () => {
    const store = useCreatureStore()
    store.applySnapshot(poses(8))
    store.applySnapshot(status(8))
    store.selectCreature('herbivore-0001')

    store.beginConnection()
    store.applySnapshot(poses(1))

    expect(store.currentPoses?.revision).toBe(1)
    expect(store.previousPoses).toBeNull()
    expect(store.statusById.size).toBe(0)
    expect(store.selectedId).toBeNull()
    expect(store.connectionGeneration).toBe(1)
  })
})
