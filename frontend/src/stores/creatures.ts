import { shallowRef } from 'vue'
import { defineStore } from 'pinia'
import type {
  CreatureModuleSnapshot,
  CreaturePoseSectionSnapshot,
  CreatureStatusSnapshot,
  CreatureSummarySnapshot,
  SpeciesSnapshot,
} from '../protocol/creatures'

export const useCreatureStore = defineStore('creatures', () => {
  const revision = shallowRef(-1)
  const connectionGeneration = shallowRef(0)
  const species = shallowRef<SpeciesSnapshot[]>([])
  const previousPoses = shallowRef<CreaturePoseSectionSnapshot | null>(null)
  const currentPoses = shallowRef<CreaturePoseSectionSnapshot | null>(null)
  const statusById = shallowRef(new Map<string, CreatureStatusSnapshot>())
  const statusRevision = shallowRef(-1)
  const summary = shallowRef<CreatureSummarySnapshot | null>(null)
  const selectedId = shallowRef<string | null>(null)

  function applySnapshot(snapshot: CreatureModuleSnapshot) {
    if (snapshot.revision > revision.value) revision.value = snapshot.revision
    if (snapshot.species) species.value = snapshot.species
    if (snapshot.poses && snapshot.poses.revision > (currentPoses.value?.revision ?? -1)) {
      previousPoses.value = currentPoses.value
      currentPoses.value = snapshot.poses
      if (selectedId.value && !snapshot.poses.items.some((item) => item.id === selectedId.value)) {
        selectedId.value = null
      }
    }
    if (snapshot.status && snapshot.status.revision > statusRevision.value) {
      statusRevision.value = snapshot.status.revision
      statusById.value = new Map(snapshot.status.items.map((item) => [item.id, item]))
    }
    if (snapshot.summary && snapshot.summary.revision > (summary.value?.revision ?? -1)) {
      summary.value = snapshot.summary
    }
  }

  function selectCreature(id: string | null) {
    selectedId.value = id
  }

  function beginConnection() {
    reset()
    connectionGeneration.value += 1
  }

  function reset() {
    revision.value = -1
    species.value = []
    previousPoses.value = null
    currentPoses.value = null
    statusById.value = new Map()
    statusRevision.value = -1
    summary.value = null
    selectedId.value = null
  }

  return {
    revision, connectionGeneration, species, previousPoses, currentPoses,
    statusById, statusRevision, summary, selectedId,
    applySnapshot, selectCreature, beginConnection, reset,
  }
})
