export interface FrameMeasurement {
  fps: number
  frameTimeMs: number
}

export class PerformanceMonitor {
  private frameTimes: number[] = []
  private warmUpMs: number
  private windowSize: number

  constructor(warmUpMs = 3000, windowSize = 120) {
    this.warmUpMs = warmUpMs
    this.windowSize = windowSize
  }

  addFrame(timestamp: number): void {
    if (timestamp < this.warmUpMs) return
    this.frameTimes.push(timestamp)
    if (this.frameTimes.length > this.windowSize + 1) this.frameTimes.shift()
  }

  measure(): FrameMeasurement | null {
    if (this.frameTimes.length < 2) return null
    const elapsed = this.frameTimes.at(-1)! - this.frameTimes[0]
    const intervals = this.frameTimes.length - 1
    if (elapsed <= 0) return null
    const frameTimeMs = elapsed / intervals
    return {
      fps: Math.round(10000 / frameTimeMs) / 10,
      frameTimeMs: Math.round(frameTimeMs * 10) / 10,
    }
  }
}
