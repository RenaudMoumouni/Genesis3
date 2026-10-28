import waterData from '../../../shared/world/water-bodies.json'

export type Point2 = readonly [number, number]
export type WaterBodyType = 'lake' | 'pond'

export interface WaterBody {
  id: string
  type: WaterBodyType
  contour: Point2[]
  surfaceElevationM: number
  maxDepthM: number
  shore: {
    innerWidthM: number
    outerWidthM: number
  }
}

export interface WaterBodyDataset {
  version: number
  coordinateSystem: {
    units: string
    xAxis: string
    yAxis: string
    zAxis: string
    [key: string]: string
  }
  terrainBounds: {
    minX: number
    maxX: number
    minZ: number
    maxZ: number
  }
  waterBodies: WaterBody[]
}

export function pointInPolygon(x: number, z: number, contour: readonly Point2[]): boolean {
  let inside = false
  for (let i = 0, j = contour.length - 1; i < contour.length; j = i++) {
    const [xi, zi] = contour[i]
    const [xj, zj] = contour[j]
    if (pointOnSegment(x, z, xi, zi, xj, zj)) return true
    if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) {
      inside = !inside
    }
  }
  return inside
}

export function signedDistanceToContour(
  x: number,
  z: number,
  contour: readonly Point2[],
): number {
  let distance = Number.POSITIVE_INFINITY
  for (let i = 0; i < contour.length; i++) {
    const [ax, az] = contour[i]
    const [bx, bz] = contour[(i + 1) % contour.length]
    distance = Math.min(distance, distanceToSegment(x, z, ax, az, bx, bz))
  }
  if (distance < 1e-9) return 0
  return pointInPolygon(x, z, contour) ? -distance : distance
}

export function validateWaterBodies(data: unknown): WaterBodyDataset {
  if (!isRecord(data) || data.version !== 1 || !isRecord(data.coordinateSystem)) {
    throw new Error('Water geography must use schema version 1 with a coordinate system')
  }
  const coordinateSystem = data.coordinateSystem
  for (const key of ['units', 'xAxis', 'yAxis', 'zAxis']) {
    if (typeof coordinateSystem[key] !== 'string') throw new Error(`Invalid coordinate system ${key}`)
  }
  if (!isRecord(data.terrainBounds)) throw new Error('Water geography requires terrain bounds')
  const bounds = data.terrainBounds
  const boundValues = ['minX', 'maxX', 'minZ', 'maxZ'].map((key) => bounds[key])
  if (!boundValues.every(isFiniteNumber)
    || Number(bounds.minX) >= Number(bounds.maxX)
    || Number(bounds.minZ) >= Number(bounds.maxZ)) {
    throw new Error('Invalid terrain bounds')
  }
  if (!Array.isArray(data.waterBodies) || data.waterBodies.length === 0) {
    throw new Error('Water geography requires water bodies')
  }

  const bodies = data.waterBodies.map((value, index) => validateBody(value, index))
  const ids = new Set<string>()
  for (const body of bodies) {
    if (ids.has(body.id)) throw new Error(`Duplicate water body id: ${body.id}`)
    ids.add(body.id)
    const margin = body.shore.outerWidthM
    for (const [x, z] of body.contour) {
      if (x - margin < Number(bounds.minX) || x + margin > Number(bounds.maxX)
        || z - margin < Number(bounds.minZ) || z + margin > Number(bounds.maxZ)) {
        throw new Error(`Water body ${body.id} extends beyond terrain bounds`)
      }
    }
  }
  for (let i = 0; i < bodies.length; i++) {
    for (let j = i + 1; j < bodies.length; j++) {
      if (bodiesOverlap(bodies[i], bodies[j])) {
        throw new Error(`Water body shores overlap: ${bodies[i].id}, ${bodies[j].id}`)
      }
    }
  }

  return {
    version: 1,
    coordinateSystem: coordinateSystem as WaterBodyDataset['coordinateSystem'],
    terrainBounds: bounds as unknown as WaterBodyDataset['terrainBounds'],
    waterBodies: bodies,
  }
}

const DATASET = validateWaterBodies(waterData)
export const WATER_BODIES = DATASET.waterBodies

export function waterBodyAt(x: number, z: number): WaterBody | null {
  return WATER_BODIES.find((body) => pointInPolygon(x, z, body.contour)) ?? null
}

export function isAquaticAt(x: number, z: number): boolean {
  return waterBodyAt(x, z) !== null
}

export function distanceToNearestWater(x: number, z: number): number {
  return Math.max(0, Math.min(...WATER_BODIES.map(
    (body) => signedDistanceToContour(x, z, body.contour),
  )))
}

export function distanceToDryShore(x: number, z: number): number {
  return Math.min(...WATER_BODIES.map(
    (body) => signedDistanceToContour(x, z, body.contour) - body.shore.outerWidthM,
  ))
}

function validateBody(value: unknown, index: number): WaterBody {
  if (!isRecord(value)) throw new Error(`Invalid water body at index ${index}`)
  if (typeof value.id !== 'string' || !value.id) throw new Error('Water body id is required')
  if (value.type !== 'lake' && value.type !== 'pond') throw new Error(`Invalid water type: ${value.type}`)
  if (!Array.isArray(value.contour) || value.contour.length < 3) {
    throw new Error(`Water body ${value.id} contour needs at least three vertices`)
  }
  const contour = value.contour.map((point) => {
    if (!Array.isArray(point) || point.length !== 2 || !point.every(isFiniteNumber)) {
      throw new Error(`Water body ${value.id} has invalid contour coordinates`)
    }
    return [Number(point[0]), Number(point[1])] as Point2
  })
  if (selfIntersects(contour)) throw new Error(`Water body ${value.id} contour self-intersects`)
  if (polygonArea(contour) <= 1e-6) throw new Error(`Water body ${value.id} contour has zero or clockwise area`)
  if (!isFiniteNumber(value.surfaceElevationM)) throw new Error(`Water body ${value.id} has invalid surface elevation`)
  if (!isFiniteNumber(value.maxDepthM) || value.maxDepthM <= 0) {
    throw new Error(`Water body ${value.id} has invalid maximum depth`)
  }
  if (!isRecord(value.shore)
    || !isFiniteNumber(value.shore.innerWidthM) || value.shore.innerWidthM <= 0
    || !isFiniteNumber(value.shore.outerWidthM) || value.shore.outerWidthM <= 0) {
    throw new Error(`Water body ${value.id} has invalid shore widths`)
  }
  return {
    id: value.id,
    type: value.type,
    contour,
    surfaceElevationM: value.surfaceElevationM,
    maxDepthM: value.maxDepthM,
    shore: {
      innerWidthM: value.shore.innerWidthM,
      outerWidthM: value.shore.outerWidthM,
    },
  }
}

function polygonArea(contour: readonly Point2[]): number {
  let area = 0
  for (let i = 0; i < contour.length; i++) {
    const [x1, z1] = contour[i]
    const [x2, z2] = contour[(i + 1) % contour.length]
    area += x1 * z2 - x2 * z1
  }
  return area / 2
}

function selfIntersects(contour: readonly Point2[]): boolean {
  for (let i = 0; i < contour.length; i++) {
    const a1 = contour[i]
    const a2 = contour[(i + 1) % contour.length]
    for (let j = i + 1; j < contour.length; j++) {
      if (i === j || (i + 1) % contour.length === j || i === (j + 1) % contour.length) continue
      const b1 = contour[j]
      const b2 = contour[(j + 1) % contour.length]
      if (segmentsIntersect(a1, a2, b1, b2)) return true
    }
  }
  return false
}

function bodiesOverlap(a: WaterBody, b: WaterBody): boolean {
  if (a.contour.some(([x, z]) => pointInPolygon(x, z, b.contour))
    || b.contour.some(([x, z]) => pointInPolygon(x, z, a.contour))) return true
  for (let i = 0; i < a.contour.length; i++) {
    for (let j = 0; j < b.contour.length; j++) {
      if (segmentsIntersect(
        a.contour[i], a.contour[(i + 1) % a.contour.length],
        b.contour[j], b.contour[(j + 1) % b.contour.length],
      )) return true
    }
  }
  let minimum = Number.POSITIVE_INFINITY
  for (const [x, z] of a.contour) minimum = Math.min(minimum, Math.abs(signedDistanceToContour(x, z, b.contour)))
  for (const [x, z] of b.contour) minimum = Math.min(minimum, Math.abs(signedDistanceToContour(x, z, a.contour)))
  return minimum <= a.shore.outerWidthM + b.shore.outerWidthM
}

function segmentsIntersect(a: Point2, b: Point2, c: Point2, d: Point2): boolean {
  const orientation = (p: Point2, q: Point2, r: Point2) => (
    (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
  )
  const abC = orientation(a, b, c)
  const abD = orientation(a, b, d)
  const cdA = orientation(c, d, a)
  const cdB = orientation(c, d, b)
  if (abC * abD < 0 && cdA * cdB < 0) return true
  const epsilon = 1e-9
  return (Math.abs(abC) < epsilon && pointOnSegment(c[0], c[1], a[0], a[1], b[0], b[1]))
    || (Math.abs(abD) < epsilon && pointOnSegment(d[0], d[1], a[0], a[1], b[0], b[1]))
    || (Math.abs(cdA) < epsilon && pointOnSegment(a[0], a[1], c[0], c[1], d[0], d[1]))
    || (Math.abs(cdB) < epsilon && pointOnSegment(b[0], b[1], c[0], c[1], d[0], d[1]))
}

function distanceToSegment(
  x: number,
  z: number,
  ax: number,
  az: number,
  bx: number,
  bz: number,
): number {
  const dx = bx - ax
  const dz = bz - az
  const lengthSquared = dx * dx + dz * dz
  if (lengthSquared === 0) return Math.hypot(x - ax, z - az)
  const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / lengthSquared))
  return Math.hypot(x - (ax + t * dx), z - (az + t * dz))
}

function pointOnSegment(
  x: number,
  z: number,
  ax: number,
  az: number,
  bx: number,
  bz: number,
): boolean {
  return distanceToSegment(x, z, ax, az, bx, bz) < 1e-9
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}
