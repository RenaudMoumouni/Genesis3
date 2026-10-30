export type CreatureBehavior =
  | 'idle' | 'explore' | 'seek_food' | 'eat' | 'seek_water' | 'drink' | 'rest' | 'dead'

export interface SpeciesSnapshot {
  id: string
  displayName: string
}

export interface CreaturePoseSnapshot {
  id: string
  xM: number
  zM: number
  headingRad: number
  speedMS: number
  behavior: CreatureBehavior
  alive: boolean
  deathTick: number | null
}

export interface CreaturePoseSectionSnapshot {
  revision: number
  tickCount: number
  items: CreaturePoseSnapshot[]
}

export interface CreatureStatusSnapshot {
  id: string
  energy: number
  hydration: number
  stamina: number
  health: number
  hunger: number
  thirst: number
  consumedFoodKg: number
  deathCause?: 'dehydration' | 'starvation' | null
}

export interface CreatureStatusSectionSnapshot {
  revision: number
  tickCount: number
  items: CreatureStatusSnapshot[]
}

export interface CreatureSummarySnapshot {
  revision: number
  populationCount: number
  aliveCount: number
  deadCount: number
  totalFoodKg: number
  totalDistanceM: number
  successfulDrinks: number
  failedPlans: number
  stuckDetections: number
  behaviorSeconds: Record<string, number>
}

export interface CreatureModuleSnapshot {
  schema: 1
  revision: number
  poseRevision: number
  statusRevision: number
  species?: SpeciesSnapshot[]
  poses?: CreaturePoseSectionSnapshot
  status?: CreatureStatusSectionSnapshot
  summary?: CreatureSummarySnapshot
}

const behaviors = new Set<CreatureBehavior>([
  'idle', 'explore', 'seek_food', 'eat', 'seek_water', 'drink', 'rest', 'dead',
])

export function parseCreatureModule(value: unknown): CreatureModuleSnapshot | null {
  if (!record(value) || value.schema !== 1) return null
  if (!integer(value.revision) || !integer(value.poseRevision) || !integer(value.statusRevision)) return null
  if (value.poseRevision > value.revision || value.statusRevision > value.revision) return null
  if (value.species !== undefined && !validSpecies(value.species)) return null
  if (value.poses !== undefined && !validPoses(value.poses, value.poseRevision)) return null
  if (value.status !== undefined && !validStatus(value.status, value.statusRevision)) return null
  if (value.summary !== undefined && !validSummary(value.summary)) return null
  return value as unknown as CreatureModuleSnapshot
}

function validSpecies(value: unknown): value is SpeciesSnapshot[] {
  return uniqueRecords(value, (item) => (
    nonEmptyString(item.id) && nonEmptyString(item.displayName)
  ))
}

function validPoses(value: unknown, revision: number): value is CreaturePoseSectionSnapshot {
  if (!record(value) || value.revision !== revision || !integer(value.tickCount)) return false
  return uniqueRecords(value.items, (item) => {
    if (!nonEmptyString(item.id) || !finite(item.xM) || !finite(item.zM)) return false
    if (!finite(item.headingRad) || !nonNegative(item.speedMS)) return false
    if (!behaviors.has(item.behavior as CreatureBehavior) || typeof item.alive !== 'boolean') return false
    if (item.deathTick !== null && !integer(item.deathTick)) return false
    return item.alive
      ? item.behavior !== 'dead' && item.deathTick === null
      : item.behavior === 'dead' && integer(item.deathTick)
  })
}

function validStatus(value: unknown, revision: number): value is CreatureStatusSectionSnapshot {
  if (!record(value) || value.revision !== revision || !integer(value.tickCount)) return false
  return uniqueRecords(value.items, (item) => (
    nonEmptyString(item.id)
      && bounded(item.energy) && bounded(item.hydration) && bounded(item.stamina)
      && bounded(item.health) && bounded(item.hunger) && bounded(item.thirst)
      && nonNegative(item.consumedFoodKg)
      && (item.deathCause === undefined || item.deathCause === null
        || item.deathCause === 'dehydration' || item.deathCause === 'starvation')
  ))
}

function validSummary(value: unknown): value is CreatureSummarySnapshot {
  if (!record(value) || !record(value.behaviorSeconds)) return false
  const counts = ['revision', 'populationCount', 'aliveCount', 'deadCount', 'successfulDrinks', 'failedPlans', 'stuckDetections']
  if (!counts.every((name) => integer(value[name]))) return false
  if (Number(value.aliveCount) + Number(value.deadCount) !== value.populationCount) return false
  return nonNegative(value.totalFoodKg) && nonNegative(value.totalDistanceM)
    && Object.values(value.behaviorSeconds).every(nonNegative)
}

function uniqueRecords(
  value: unknown,
  validate: (item: Record<string, unknown>) => boolean,
): boolean {
  if (!Array.isArray(value)) return false
  const ids = new Set<string>()
  for (const item of value) {
    if (!record(item) || !validate(item) || ids.has(String(item.id))) return false
    ids.add(String(item.id))
  }
  return true
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function nonEmptyString(value: unknown): value is string {
  return typeof value === 'string' && value.length > 0
}

function finite(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

function integer(value: unknown): value is number {
  return Number.isInteger(value) && Number(value) >= 0
}

function nonNegative(value: unknown): value is number {
  return finite(value) && value >= 0
}

function bounded(value: unknown): value is number {
  return nonNegative(value) && value <= 1
}
