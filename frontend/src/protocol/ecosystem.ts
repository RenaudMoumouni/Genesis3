export interface WeatherSnapshot {
  revision: number
  regime: 'clear' | 'cloudy' | 'rain' | 'storm'
  temperatureC: number
  relativeHumidity: number
  cloudCover: number
  precipitationMmH: number
  windSpeedMS: number
  windDirectionRad: number
  stormIntensity: number
  lightningEventId: number
}

export interface EcosystemSummarySnapshot {
  revision: number
  dayIndex: number
  lastTick: number
  meanSoilMoisture: number
  minSoilMoisture: number
  maxSoilMoisture: number
  totalBiomassKg: number
  stressedCellCount: number
  resourceRichCellCount: number
  biomeCellCounts: Record<string, number>
}

export interface StaticSpatialSnapshot {
  revision: number
  biomeId: number[]
  waterFraction: number[]
  shoreInfluence: number[]
  fertility: number[]
}

export interface DynamicSpatialSnapshot {
  revision: number
  soilMoisture: number[]
  biomassKgM2: number[]
  plantCondition: number[]
  resourceKg: number[]
}

export interface SpatialSnapshot {
  staticRevision: number
  width: number
  height: number
  cellSizeM: number
  minX: number
  minZ: number
  static?: StaticSpatialSnapshot
  dynamic?: DynamicSpatialSnapshot
}

export interface EcosystemModuleSnapshot {
  schema: 1
  revision: number
  weather: WeatherSnapshot
  summary: EcosystemSummarySnapshot
  spatial?: SpatialSnapshot
}

const regimes = new Set(['clear', 'cloudy', 'rain', 'storm'])

export function parseEcosystemModule(value: unknown): EcosystemModuleSnapshot | null {
  if (!record(value) || value.schema !== 1 || !integer(value.revision)) return null
  if (!validWeather(value.weather) || !validSummary(value.summary)) return null
  if (value.spatial !== undefined && !validSpatial(value.spatial)) return null
  return value as unknown as EcosystemModuleSnapshot
}

function validWeather(value: unknown): value is WeatherSnapshot {
  if (!record(value) || !integer(value.revision) || !regimes.has(String(value.regime))) return false
  return finite(value.temperatureC)
    && bounded(value.relativeHumidity) && bounded(value.cloudCover)
    && nonNegative(value.precipitationMmH) && nonNegative(value.windSpeedMS)
    && finite(value.windDirectionRad) && bounded(value.stormIntensity)
    && integer(value.lightningEventId)
}

function validSummary(value: unknown): value is EcosystemSummarySnapshot {
  if (!record(value)) return false
  const finiteFields = ['meanSoilMoisture', 'minSoilMoisture', 'maxSoilMoisture', 'totalBiomassKg']
  const integerFields = ['revision', 'dayIndex', 'lastTick', 'stressedCellCount', 'resourceRichCellCount']
  return finiteFields.every((name) => finite(value[name]))
    && integerFields.every((name) => integer(value[name]))
    && record(value.biomeCellCounts)
    && Object.values(value.biomeCellCounts).every(integer)
}

function validSpatial(value: unknown): value is SpatialSnapshot {
  if (!record(value) || !integer(value.width) || value.width === 0
    || !integer(value.height) || value.height === 0 || !finite(value.cellSizeM) || value.cellSizeM <= 0) return false
  if (!integer(value.staticRevision) || !finite(value.minX) || !finite(value.minZ)) return false
  if (value.static !== undefined) {
    if (!record(value.static) || value.static.revision !== value.staticRevision) return false
    if (!array(value.static.biomeId, value.width * value.height, (item) => integer(item) && item <= 3)) return false
    if (!array(value.static.waterFraction, value.width * value.height, bounded)
      || !array(value.static.shoreInfluence, value.width * value.height, bounded)
      || !array(value.static.fertility, value.width * value.height, bounded)) return false
  }
  if (value.dynamic !== undefined) {
    if (!record(value.dynamic) || !integer(value.dynamic.revision)) return false
    if (!array(value.dynamic.soilMoisture, value.width * value.height, bounded)
      || !array(value.dynamic.biomassKgM2, value.width * value.height, nonNegative)
      || !array(value.dynamic.plantCondition, value.width * value.height, bounded)
      || !array(value.dynamic.resourceKg, value.width * value.height, nonNegative)) return false
  }
  return true
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function finite(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

function integer(value: unknown): value is number {
  return Number.isInteger(value) && Number(value) >= 0
}

function bounded(value: unknown): value is number {
  return finite(value) && value >= 0 && value <= 1
}

function nonNegative(value: unknown): value is number {
  return finite(value) && value >= 0
}

function array(value: unknown, length: number, validate: (item: unknown) => boolean): value is number[] {
  return Array.isArray(value) && value.length === length && value.every(validate)
}
