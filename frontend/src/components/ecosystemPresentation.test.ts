import { describe, expect, it } from 'vitest'
import { ecosystemRows } from './ecosystemPresentation'

describe('ecosystem panel presentation', () => {
  it('is safe while loading legacy messages', () => {
    expect(ecosystemRows(null, null)).toEqual([{ label: 'Status', value: 'Waiting for ecology data' }])
  })

  it('formats authoritative weather and ecology values with units', () => {
    const rows = ecosystemRows({
      revision: 2, regime: 'rain', temperatureC: 12.4, relativeHumidity: 0.8,
      cloudCover: 0.9, precipitationMmH: 3.25, windSpeedMS: 6.1,
      windDirectionRad: 1, stormIntensity: 0.2, lightningEventId: 0,
    }, {
      revision: 2, dayIndex: 4, lastTick: 100000, meanSoilMoisture: 0.534,
      minSoilMoisture: 0.2, maxSoilMoisture: 0.9, totalBiomassKg: 8120,
      stressedCellCount: 17, resourceRichCellCount: 230,
      biomeCellCounts: { aquatic: 51, riparian: 80, meadow: 766, woodland: 703 },
    })
    expect(rows).toContainEqual({ label: 'Day', value: '5' })
    expect(rows).toContainEqual({ label: 'Weather', value: 'Rain' })
    expect(rows).toContainEqual({ label: 'Temperature', value: '12.4 °C' })
    expect(rows).toContainEqual({ label: 'Rain', value: '3.3 mm/h' })
    expect(rows).toContainEqual({ label: 'Soil moisture', value: '53%' })
    expect(rows).toContainEqual({ label: 'Biomass', value: '8,120 kg' })
  })
})
