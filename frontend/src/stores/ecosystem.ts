import { computed, shallowRef } from 'vue'
import { defineStore } from 'pinia'
import type {
  DynamicSpatialSnapshot,
  EcosystemModuleSnapshot,
  EcosystemSummarySnapshot,
  StaticSpatialSnapshot,
  SpatialSnapshot,
  WeatherSnapshot,
} from '../protocol/ecosystem'

export const useEcosystemStore = defineStore('ecosystem', () => {
  const revision = shallowRef(-1)
  const connectionGeneration = shallowRef(0)
  const weather = shallowRef<WeatherSnapshot | null>(null)
  const summary = shallowRef<EcosystemSummarySnapshot | null>(null)
  const staticSpatial = shallowRef<StaticSpatialSnapshot | null>(null)
  const dynamicSpatial = shallowRef<DynamicSpatialSnapshot | null>(null)
  const spatialMetadata = shallowRef<Pick<SpatialSnapshot, 'width' | 'height' | 'cellSizeM' | 'minX' | 'minZ'> | null>(null)

  const visualState = computed(() => (
    weather.value && summary.value && staticSpatial.value && dynamicSpatial.value && spatialMetadata.value
      ? {
          weather: weather.value,
          summary: summary.value,
          static: staticSpatial.value,
          dynamic: dynamicSpatial.value,
          spatial: spatialMetadata.value,
          connectionGeneration: connectionGeneration.value,
        }
      : null
  ))

  function applySnapshot(snapshot: EcosystemModuleSnapshot) {
    if (snapshot.revision >= revision.value) revision.value = snapshot.revision
    if (!weather.value || snapshot.weather.revision >= weather.value.revision) weather.value = snapshot.weather
    if (!summary.value || snapshot.summary.revision >= summary.value.revision) summary.value = snapshot.summary
    if (snapshot.revision < revision.value) return
    const spatial = snapshot.spatial
    if (spatial && snapshot.revision >= revision.value) {
      const { width, height, cellSizeM, minX, minZ } = spatial
      const previous = spatialMetadata.value
      if (previous && (previous.width !== width || previous.height !== height
        || previous.cellSizeM !== cellSizeM || previous.minX !== minX || previous.minZ !== minZ)) {
        staticSpatial.value = null
        dynamicSpatial.value = null
      }
      spatialMetadata.value = { width, height, cellSizeM, minX, minZ }
    }
    if (spatial?.static && (!staticSpatial.value || spatial.static.revision >= staticSpatial.value.revision)) {
      staticSpatial.value = spatial.static
    }
    if (spatial?.dynamic && (!dynamicSpatial.value || spatial.dynamic.revision >= dynamicSpatial.value.revision)) {
      dynamicSpatial.value = spatial.dynamic
    }
  }

  function beginConnection() {
    reset()
    connectionGeneration.value += 1
  }

  function reset() {
    revision.value = -1
    weather.value = null
    summary.value = null
    staticSpatial.value = null
    dynamicSpatial.value = null
    spatialMetadata.value = null
  }

  return {
    revision, connectionGeneration, weather, summary, staticSpatial, dynamicSpatial, visualState,
    applySnapshot, beginConnection, reset,
  }
})
