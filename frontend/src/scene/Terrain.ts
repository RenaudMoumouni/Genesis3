import * as THREE from 'three'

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

const TERRAIN_SIZE = 200
const SEGMENTS = 128
const HEIGHT_SCALE = 15

export function heightAt(x: number, z: number): number {
  const nx = (x + TERRAIN_SIZE / 2) / TERRAIN_SIZE * 4
  const nz = (z + TERRAIN_SIZE / 2) / TERRAIN_SIZE * 4
  return fbm(nx, nz) * HEIGHT_SCALE - HEIGHT_SCALE * 0.3
}

export function slopeAt(x: number, z: number): number {
  const sampleDistance = 0.5
  const dx = (heightAt(x + sampleDistance, z) - heightAt(x - sampleDistance, z))
    / (sampleDistance * 2)
  const dz = (heightAt(x, z + sampleDistance) - heightAt(x, z - sampleDistance))
    / (sampleDistance * 2)
  return Math.hypot(dx, dz)
}

export interface TerrainResult {
  mesh: THREE.Mesh
  heightAt: (x: number, z: number) => number
  slopeAt: (x: number, z: number) => number
  dispose: () => void
}

export function createTerrain(): TerrainResult {
  const geo = new THREE.PlaneGeometry(TERRAIN_SIZE, TERRAIN_SIZE, SEGMENTS, SEGMENTS)
  geo.rotateX(-Math.PI / 2)

  const pos = geo.attributes.position
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i)
    const z = pos.getZ(i)
    pos.setY(i, heightAt(x, z))
  }
  geo.computeVertexNormals()

  const mat = new THREE.MeshStandardMaterial({
    color: 0x4a7c3f,
    roughness: 0.9,
    flatShading: false,
  })

  const mesh = new THREE.Mesh(geo, mat)
  mesh.receiveShadow = true

  return {
    mesh,
    heightAt,
    slopeAt,
    dispose() {
      geo.dispose()
      mat.dispose()
    },
  }
}
