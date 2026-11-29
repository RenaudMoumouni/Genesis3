import { describe, expect, it } from 'vitest'
import type { CreaturePoseSnapshot, CreatureStatusSnapshot } from '../protocol/creatures'
import { creatureRows, orderedCreaturePoses } from './creaturePresentation'

const pose: CreaturePoseSnapshot = {
  id: 'herbivore-0002', xM: 12.34, zM: -5.67, headingRad: 0,
  speedMS: 0, behavior: 'drink', alive: true, deathTick: null,
}
const status: CreatureStatusSnapshot = {
  id: pose.id, energy: 0.8, hydration: 0.7, stamina: 0.6, health: 1,
  hunger: 0.2, thirst: 0.3, consumedFoodKg: 1.234, deathCause: null,
}

describe('creature presentation', () => {
  it('formats bounded physiology, behavior, intake, and position readably', () => {
    expect(creatureRows(pose, status)).toEqual([
      { label: 'State', value: 'Drinking' },
      { label: 'Health', value: '100%' },
      { label: 'Energy', value: '80%' },
      { label: 'Hunger', value: '20%' },
      { label: 'Hydration', value: '70%' },
      { label: 'Thirst', value: '30%' },
      { label: 'Stamina', value: '60%' },
      { label: 'Food eaten', value: '1.23 kg' },
      { label: 'Position', value: '12.3, -5.7 m' },
      { label: 'Life', value: 'Alive' },
    ])
  })

  it('shows the terminal state and cause for a retained dead animal', () => {
    const dead = { ...pose, alive: false, behavior: 'dead' as const, deathTick: 99 }
    const deadStatus = { ...status, health: 0, deathCause: 'dehydration' as const }

    const rows = creatureRows(dead, deadStatus)
    expect(rows.find((row) => row.label === 'State')?.value).toBe('Dead')
    expect(rows.find((row) => row.label === 'Life')?.value).toBe('Dead — Dehydration')
  })

  it('is safe without a selection and sorts stable IDs', () => {
    expect(creatureRows(null, null)).toEqual([])
    expect(orderedCreaturePoses([
      { ...pose, id: 'herbivore-0010' },
      { ...pose, id: 'herbivore-0002' },
      { ...pose, id: 'herbivore-0001' },
    ]).map((item) => item.id)).toEqual([
      'herbivore-0001', 'herbivore-0002', 'herbivore-0010',
    ])
  })
})
