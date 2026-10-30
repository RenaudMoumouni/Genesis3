import type { CreaturePoseSnapshot, CreatureStatusSnapshot } from '../protocol/creatures'
import type { EcosystemRow } from './ecosystemPresentation'

const behaviorLabels: Record<CreaturePoseSnapshot['behavior'], string> = {
  idle: 'Idle',
  explore: 'Exploring',
  seek_food: 'Seeking food',
  eat: 'Eating',
  seek_water: 'Seeking water',
  drink: 'Drinking',
  rest: 'Resting',
  dead: 'Dead',
}

export function orderedCreaturePoses(items: CreaturePoseSnapshot[]): CreaturePoseSnapshot[] {
  return [...items].sort((left, right) => left.id.localeCompare(right.id))
}

export function creatureRows(
  pose: CreaturePoseSnapshot | null,
  status: CreatureStatusSnapshot | null,
): EcosystemRow[] {
  if (!pose) return []
  const rows: EcosystemRow[] = [{ label: 'State', value: behaviorLabels[pose.behavior] }]
  if (status) {
    rows.push(
      { label: 'Health', value: percent(status.health) },
      { label: 'Energy', value: percent(status.energy) },
      { label: 'Hunger', value: percent(status.hunger) },
      { label: 'Hydration', value: percent(status.hydration) },
      { label: 'Thirst', value: percent(status.thirst) },
      { label: 'Stamina', value: percent(status.stamina) },
      { label: 'Food eaten', value: `${status.consumedFoodKg.toFixed(2)} kg` },
    )
  }
  rows.push(
    { label: 'Position', value: `${pose.xM.toFixed(1)}, ${pose.zM.toFixed(1)} m` },
    {
      label: 'Life',
      value: pose.alive
        ? 'Alive'
        : `Dead${status?.deathCause ? ` — ${capitalize(status.deathCause)}` : ''}`,
    },
  )
  return rows
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`
}

function capitalize(value: string): string {
  return value[0].toUpperCase() + value.slice(1)
}
