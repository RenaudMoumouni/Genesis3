import type { EcosystemSummarySnapshot, WeatherSnapshot } from '../protocol/ecosystem'

export interface EcosystemRow { label: string, value: string }

export function ecosystemRows(
  weather: WeatherSnapshot | null,
  summary: EcosystemSummarySnapshot | null,
): EcosystemRow[] {
  if (!weather || !summary) return [{ label: 'Status', value: 'Waiting for ecology data' }]
  return [
    { label: 'Day', value: String(summary.dayIndex + 1) },
    { label: 'Weather', value: weather.regime[0].toUpperCase() + weather.regime.slice(1) },
    { label: 'Temperature', value: `${weather.temperatureC.toFixed(1)} °C` },
    { label: 'Clouds', value: `${Math.round(weather.cloudCover * 100)}%` },
    { label: 'Rain', value: `${weather.precipitationMmH.toFixed(1)} mm/h` },
    { label: 'Wind', value: `${weather.windSpeedMS.toFixed(1)} m/s` },
    { label: 'Soil moisture', value: `${Math.round(summary.meanSoilMoisture * 100)}%` },
    { label: 'Biomass', value: `${Math.round(summary.totalBiomassKg).toLocaleString('en-US')} kg` },
    { label: 'Stressed cells', value: String(summary.stressedCellCount) },
    { label: 'Resource-rich', value: String(summary.resourceRichCellCount) },
  ]
}
