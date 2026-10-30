export function formatSimulationTime(timeSeconds: number): string {
  const totalSeconds = Math.floor(timeSeconds)
  const totalMinutes = Math.floor(totalSeconds / 60)
  const days = Math.floor(totalMinutes / 1440) + 1
  const hours = Math.floor((totalMinutes % 1440) / 60)
  const minutes = totalMinutes % 60
  const seconds = totalSeconds % 60
  return `Day ${days} — ${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`
}
