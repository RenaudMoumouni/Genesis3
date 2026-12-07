import * as THREE from 'three'
import type { NatureAssets } from './AssetLoader'
import type { DynamicSpatialSnapshot, StaticSpatialSnapshot } from '../protocol/ecosystem'
import { createEcologyTexture, ECOLOGY_GRID, type SpatialMetadata } from './EcologyTexture'
import { distanceToNearestWater, signedDistanceToContour, WATER_BODIES } from './WaterBodies'

// Simple 2D value noise — good enough for rolling hills, no deps
function hash(x: number, z: number): number {
  let n = x * 127.1 + z * 311.7
  n = Math.sin(n) * 43758.5453
  return n - Math.floor(n)
}

function smoothNoise(x: number, z: number): number {
  const ix = Math.floor(x), iz = Math.floor(z)
  const fx = x - ix, fz = z - iz
  const sx = fx * fx * (3 - 2 * fx)
  const sz = fz * fz * (3 - 2 * fz)
  const a = hash(ix, iz)
  const b = hash(ix + 1, iz)
  const c = hash(ix, iz + 1)
  const d = hash(ix + 1, iz + 1)
  return a + (b - a) * sx + (c - a) * sz + (a - b - c + d) * sx * sz
}

function fbm(x: number, z: number, octaves: number = 4): number {
  let val = 0, amp = 1, freq = 1, max = 0
  for (let i = 0; i < octaves; i++) {
    val += smoothNoise(x * freq, z * freq) * amp
    max += amp
    amp *= 0.5
    freq *= 2
  }
  return val / max
}

const SEGMENTS = 128
const HEIGHT_SCALE = 15

export function baseHeightAt(x: number, z: number): number {
  // Keep the historical noise wavelength in metres when the world expands.
  const nx = (x + 100) / 200 * 4
  const nz = (z + 100) / 200 * 4
  return fbm(nx, nz) * HEIGHT_SCALE - HEIGHT_SCALE * 0.3
}

export function heightAt(x: number, z: number): number {
  const base = baseHeightAt(x, z)
  let height = base
  for (const body of WATER_BODIES) {
    const distance = signedDistanceToContour(x, z, body.contour)
    if (distance > body.shore.outerWidthM) continue
    const shelf = body.surfaceElevationM - 0.12
    const carved = distance >= 0
      ? THREE.MathUtils.lerp(shelf, base, smoothstep(distance / body.shore.outerWidthM))
      : shelf - body.maxDepthM * smoothstep(-distance / body.shore.innerWidthM)
    height = Math.min(height, carved)
  }
  return height
}

export function slopeAt(x: number, z: number): number {
  const sampleDistance = 0.5
  const dx = (heightAt(x + sampleDistance, z) - heightAt(x - sampleDistance, z))
    / (sampleDistance * 2)
  const dz = (heightAt(x, z + sampleDistance) - heightAt(x, z - sampleDistance))
    / (sampleDistance * 2)
  return Math.hypot(dx, dz)
}

export function classifyTerrainColor(height: number, slope: number): number {
  if (slope > 0.55) return 0x6f715e
  if (height < 0.5) return 0x315f46
  return 0x5c7f3f
}

export function terrainColorAt(x: number, z: number): number {
  const slope = slopeAt(x, z)
  const color = new THREE.Color(classifyTerrainColor(heightAt(x, z), slope))
  const shoreDistance = distanceToNearestWater(x, z)
  if (shoreDistance < 8 && slope <= 0.55) {
    color.lerp(new THREE.Color(0x2f6546), (1 - shoreDistance / 8) * 0.42)
  }
  const variation = smoothNoise(x * 0.08, z * 0.08) - 0.5
  color.offsetHSL(variation * 0.03, variation * 0.06, variation * 0.045)
  return color.getHex()
}

export interface TerrainResult {
  mesh: THREE.Mesh
  heightAt: (x: number, z: number) => number
  slopeAt: (x: number, z: number) => number
  applyEcology: (staticSnapshot: StaticSpatialSnapshot, dynamicSnapshot: DynamicSpatialSnapshot, generation?: number) => void
  dispose: () => void
}

export function createTerrainGeometry(metadata: SpatialMetadata = ECOLOGY_GRID): THREE.BufferGeometry {
  const widthM = metadata.width * metadata.cellSizeM
  const lengthM = metadata.height * metadata.cellSizeM
  const xs = terrainCoordinates(0, metadata)
  const zs = terrainCoordinates(1, metadata)
  const positions: number[] = []
  const uvs: number[] = []
  const indices: number[] = []

  for (const z of zs) {
    for (const x of xs) {
      positions.push(x, heightAt(x, z), z)
      uvs.push((x - metadata.minX) / widthM, (z - metadata.minZ) / lengthM)
    }
  }
  for (let z = 0; z < zs.length - 1; z++) {
    for (let x = 0; x < xs.length - 1; x++) {
      const a = z * xs.length + x
      const b = a + 1
      const c = a + xs.length
      const d = c + 1
      indices.push(a, c, b, b, c, d)
    }
  }

  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2))
  geometry.setIndex(indices)
  geometry.computeVertexNormals()
  return geometry
}

export function createTerrain(textures?: NatureAssets['terrain'], metadata?: SpatialMetadata): TerrainResult {
  const world = metadata ?? ECOLOGY_GRID
  const geo = createTerrainGeometry(world)

  const pos = geo.attributes.position
  const colors = new Float32Array(pos.count * 3)
  const color = new THREE.Color()
  for (let i = 0; i < pos.count; i++) {
    color.setHex(terrainColorAt(pos.getX(i), pos.getZ(i)))
    color.toArray(colors, i * 3)
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3))

  for (const texture of Object.values(textures ?? {})) texture?.repeat.set(22, 22)

  const mat = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    map: textures?.groundColor ?? null,
    normalMap: textures?.groundNormal ?? null,
    roughnessMap: textures?.groundRoughness ?? null,
    normalScale: new THREE.Vector2(0.75, 0.75),
    roughness: 0.95,
    vertexColors: true,
    flatShading: false,
  })
  const ecology = createEcologyTexture(world.width, world.height)
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.ecologyMap = { value: ecology.texture }
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec2 vEcologyUv;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>\nvEcologyUv = (position.xz - vec2(${world.minX}, ${world.minZ})) / vec2(${world.width * world.cellSizeM}, ${world.height * world.cellSizeM});`)
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform sampler2D ecologyMap;\nvarying vec2 vEcologyUv;')
      .replace('#include <color_fragment>', `#include <color_fragment>
        vec4 ecology = texture2D(ecologyMap, vEcologyUv);
        vec3 biomeTint = mix(vec3(0.96, 0.90, 0.82), vec3(0.80, 1.06, 0.76), ecology.b);
        biomeTint = mix(biomeTint, vec3(0.76, 0.91, 0.82), ecology.r * 0.22);
        diffuseColor.rgb *= biomeTint;`)
  }
  mat.customProgramCacheKey = () => `genesis-ecology-v1-${world.width}-${world.height}-${world.cellSizeM}-${world.minX}-${world.minZ}`

  const mesh = new THREE.Mesh(geo, mat)
  mesh.receiveShadow = true
  mesh.userData.renderCategory = 'terrain'

  return {
    mesh,
    heightAt,
    slopeAt,
    applyEcology(staticSnapshot, dynamicSnapshot, generation) {
      ecology.apply(staticSnapshot, dynamicSnapshot, generation)
    },
    dispose() {
      geo.dispose()
      mat.dispose()
      ecology.dispose()
    },
  }
}

function terrainCoordinates(axis: 0 | 1, metadata: SpatialMetadata): number[] {
  const minimumBound = axis === 0 ? metadata.minX : metadata.minZ
  const maximumBound = minimumBound + (axis === 0 ? metadata.width : metadata.height) * metadata.cellSizeM
  const coordinates = new Set<number>()
  for (let index = 0; index <= SEGMENTS; index++) {
    coordinates.add(roundCoordinate(minimumBound + index * (maximumBound - minimumBound) / SEGMENTS))
  }
  for (const body of WATER_BODIES) {
    const values = body.contour.map((point) => point[axis])
    const minimum = Math.min(...values) - body.shore.outerWidthM
    const maximum = Math.max(...values) + body.shore.outerWidthM
    for (let value = Math.ceil(minimum * 2) / 2; value <= maximum; value += 0.5) {
      coordinates.add(roundCoordinate(value))
    }
    coordinates.add(roundCoordinate(minimum))
    coordinates.add(roundCoordinate(maximum))
  }
  return [...coordinates].sort((a, b) => a - b)
}

function smoothstep(value: number): number {
  const t = THREE.MathUtils.clamp(value, 0, 1)
  return t * t * (3 - 2 * t)
}

function roundCoordinate(value: number): number {
  return Math.round(value * 1_000_000) / 1_000_000
}
