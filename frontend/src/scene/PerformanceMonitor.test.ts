import { describe, expect, it } from 'vitest'
import { PerformanceMonitor } from './PerformanceMonitor'

describe('PerformanceMonitor', () => {
  it('returns no measurement before warm-up and samples exist', () => {
    const monitor = new PerformanceMonitor(1000, 4)
    monitor.addFrame(500)
    monitor.addFrame(900)

    expect(monitor.measure()).toBeNull()
  })

  it('calculates rolling fps and frame time after warm-up', () => {
    const monitor = new PerformanceMonitor(1000, 4)
    for (const time of [1000, 1016, 1032, 1048, 1064]) monitor.addFrame(time)

    expect(monitor.measure()).toEqual({ fps: 62.5, frameTimeMs: 16 })
  })

  it('keeps only the configured rolling frame window', () => {
    const monitor = new PerformanceMonitor(0, 2)
    for (const time of [0, 10, 30, 50]) monitor.addFrame(time)

    expect(monitor.measure()).toEqual({ fps: 50, frameTimeMs: 20 })
  })
})
