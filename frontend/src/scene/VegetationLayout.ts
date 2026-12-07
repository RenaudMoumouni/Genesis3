import { ECOLOGY_GRID, type SpatialMetadata } from './EcologyTexture'

export type VegetationSpecies = 'broadleaf' | 'conifer' | 'grass' | 'rock'

export interface TerrainSampler {
  heightAt: (x: number, z: number) => number
  slopeAt: (x: number, z: number) => number
  isAquaticAt: (x: number, z: number) => boolean
  distanceToWater: (x: number, z: number) => number
}

export interface VegetationInstance {
  species: VegetationSpecies
  x: number
  y: number
  z: number
  rotationY: number
  scale: number
}

export interface VegetationLayout {
  trees: VegetationInstance[]
  grass: VegetationInstance[]
  rocks: VegetationInstance[]
}

const SPREAD = 88
const TREE_MIN_DISTANCE = 3
const TREE_SLOPE_LIMIT = 0.45

export function createProceduralVegetationLayout(
  terrain: TerrainSampler,
  seed: number,
  metadata: SpatialMetadata = ECOLOGY_GRID,
): VegetationLayout {
  const random = seededRandom(seed)
  const width = metadata.width * metadata.cellSizeM
  const length = metadata.height * metadata.cellSizeM
  const centerX = metadata.minX + width / 2
  const centerZ = metadata.minZ + length / 2
  const legacy = width === 200 && length === 200 && centerX === 0 && centerZ === 0
  const inBounds = (point: { x: number, z: number }) => legacy || (
    point.x >= metadata.minX && point.x < metadata.minX + width
    && point.z >= metadata.minZ && point.z < metadata.minZ + length
  )
  const clusters = Array.from({ length: 8 }, () => ({
    x: centerX + (random() - 0.5) * SPREAD * 2 * (width / 200),
    z: centerZ + (random() - 0.5) * SPREAD * 2 * (length / 200),
  }))
  const trees: VegetationInstance[] = []
  const grass: VegetationInstance[] = []
  const rocks: VegetationInstance[] = []

  fillInstances(trees, 160, 4000, () => {
    const point = clusteredPoint(clusters, 16, random)
    if (!inBounds(point)) return null
    if (!eligiblePlant(point.x, point.z, terrain, TREE_SLOPE_LIMIT, 1)) return null
    if (trees.some((tree) => Math.hypot(tree.x - point.x, tree.z - point.z) < TREE_MIN_DISTANCE)) {
      return null
    }
    return makeInstance(random() < 0.94 ? 'broadleaf' : 'conifer', point, terrain, random, 0.7, 1.35)
  })

  fillInstances(grass, 1200, 4000, () => {
    const point = clusteredPoint(clusters, 26, random)
    if (!inBounds(point)) return null
    if (!eligiblePlant(point.x, point.z, terrain, TREE_SLOPE_LIMIT, 0.2)) return null
    return makeInstance('grass', point, terrain, random, 0.65, 1.4)
  })

  fillInstances(rocks, 60, 600, () => {
    const point = uniformPoint(random)
    point.x = centerX + point.x * (width / 200)
    point.z = centerZ + point.z * (length / 200)
    if (!inBounds(point)) return null
    if (terrain.isAquaticAt(point.x, point.z)
      || terrain.distanceToWater(point.x, point.z) < 0
      || terrain.slopeAt(point.x, point.z) > 0.9) return null
    return makeInstance('rock', point, terrain, random, 0.45, 1.25)
  })

  return { trees, grass, rocks }
}

function fillInstances(
  target: VegetationInstance[],
  count: number,
  attempts: number,
  create: () => VegetationInstance | null,
) {
  for (let i = 0; i < attempts && target.length < count; i++) {
    const instance = create()
    if (instance) target.push(instance)
  }
}

function eligiblePlant(
  x: number,
  z: number,
  terrain: TerrainSampler,
  slopeLimit: number,
  shoreClearance: number,
) {
  return !terrain.isAquaticAt(x, z)
    && terrain.distanceToWater(x, z) >= shoreClearance
    && terrain.slopeAt(x, z) <= slopeLimit
}

function makeInstance(
  species: VegetationSpecies,
  point: { x: number, z: number },
  terrain: TerrainSampler,
  random: () => number,
  minScale: number,
  maxScale: number,
): VegetationInstance {
  return {
    species,
    x: point.x,
    y: terrain.heightAt(point.x, point.z),
    z: point.z,
    rotationY: random() * Math.PI * 2,
    scale: minScale + random() * (maxScale - minScale),
  }
}

function clusteredPoint(
  clusters: { x: number, z: number }[],
  radius: number,
  random: () => number,
) {
  const cluster = clusters[Math.floor(random() * clusters.length)]
  const distance = Math.sqrt(random()) * radius
  const angle = random() * Math.PI * 2
  return {
    x: cluster.x + Math.cos(angle) * distance,
    z: cluster.z + Math.sin(angle) * distance,
  }
}

function uniformPoint(random: () => number) {
  return {
    x: (random() - 0.5) * SPREAD * 2,
    z: (random() - 0.5) * SPREAD * 2,
  }
}

function seededRandom(seed: number): () => number {
  let state = Math.abs(Math.trunc(seed)) % 2147483647 || 1
  return () => {
    state = state * 16807 % 2147483647
    return (state - 1) / 2147483646
  }
}
