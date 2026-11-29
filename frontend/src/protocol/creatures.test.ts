import { describe, expect, it } from 'vitest'
import { parseCreatureModule } from './creatures'

function moduleSnapshot() {
  return {
    schema: 1,
    revision: 5,
    poseRevision: 5,
    statusRevision: 4,
    species: [{ id: 'roe-deer', displayName: 'Roe Deer' }],
    poses: {
      revision: 5,
      tickCount: 120,
      items: [
        {
          id: 'herbivore-0001', xM: 1, zM: 2, headingRad: 0.5, speedMS: 0.025,
          behavior: 'explore', alive: true, deathTick: null as number | null,
        },
      ],
    },
    status: {
      revision: 4,
      tickCount: 120,
      items: [
        {
          id: 'herbivore-0001', energy: 0.8, hydration: 0.7, stamina: 0.6,
          health: 1, hunger: 0.2, thirst: 0.3, consumedFoodKg: 0.1,
        },
      ],
    },
    summary: {
      revision: 5, populationCount: 1, aliveCount: 1, deadCount: 0,
      totalFoodKg: 0.1, totalDistanceM: 4, successfulDrinks: 0,
      failedPlans: 0, stuckDetections: 0, behaviorSeconds: { exploration: 120 },
    },
  }
}

describe('parseCreatureModule', () => {
  it('accepts complete and compact additive v1 modules', () => {
    expect(parseCreatureModule(moduleSnapshot())?.poses?.items).toHaveLength(1)
    expect(parseCreatureModule({ schema: 1, revision: 0, poseRevision: 0, statusRevision: 0 }))
      .toEqual({ schema: 1, revision: 0, poseRevision: 0, statusRevision: 0 })
  })

  it.each([
    ['NaN position', (value: ReturnType<typeof moduleSnapshot>) => { value.poses.items[0].xM = NaN }],
    ['invalid reserve', (value: ReturnType<typeof moduleSnapshot>) => { value.status.items[0].energy = 2 }],
    ['unknown behavior', (value: ReturnType<typeof moduleSnapshot>) => { value.poses.items[0].behavior = 'hunt' }],
    ['section revision mismatch', (value: ReturnType<typeof moduleSnapshot>) => { value.poses.revision = 4 }],
    ['duplicate pose IDs', (value: ReturnType<typeof moduleSnapshot>) => { value.poses.items.push({ ...value.poses.items[0] }) }],
    ['duplicate status IDs', (value: ReturnType<typeof moduleSnapshot>) => { value.status.items.push({ ...value.status.items[0] }) }],
    ['duplicate species IDs', (value: ReturnType<typeof moduleSnapshot>) => { value.species.push({ ...value.species[0] }) }],
  ])('rejects %s', (_, mutate) => {
    const value = moduleSnapshot()
    mutate(value)
    expect(parseCreatureModule(value)).toBeNull()
  })

  it('retains dead records with a death tick', () => {
    const value = moduleSnapshot()
    value.poses.items[0].alive = false
    value.poses.items[0].behavior = 'dead'
    value.poses.items[0].deathTick = 100

    expect(parseCreatureModule(value)?.poses?.items[0].deathTick).toBe(100)
  })

  it('rejects a dead record without a death tick and a living dead behavior', () => {
    const dead = moduleSnapshot()
    dead.poses.items[0].alive = false
    dead.poses.items[0].behavior = 'dead'
    expect(parseCreatureModule(dead)).toBeNull()

    const living = moduleSnapshot()
    living.poses.items[0].behavior = 'dead'
    expect(parseCreatureModule(living)).toBeNull()
  })

  it('returns null for an ecosystem-only legacy message', () => {
    expect(parseCreatureModule(undefined)).toBeNull()
  })
})
