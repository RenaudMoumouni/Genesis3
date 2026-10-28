import * as THREE from 'three'

const GRASS_COUNT = 6000
const TREE_COUNT = 300
const SPREAD = 90

function seededRandom(seed: number): () => number {
  let s = seed
  return () => {
    s = (s * 16807 + 0) % 2147483647
    return (s - 1) / 2147483646
  }
}

function createGrass(heightAt: (x: number, z: number) => number): THREE.InstancedMesh {
  const shape = new THREE.BufferGeometry()
  const verts = new Float32Array([
    -0.05, 0, 0, 0.05, 0, 0, 0, 0.4, 0,
    0, 0, -0.05, 0, 0, 0.05, 0, 0.4, 0,
  ])
  shape.setAttribute('position', new THREE.BufferAttribute(verts, 3))
  shape.computeVertexNormals()

  const mat = new THREE.MeshStandardMaterial({
    color: 0x3d8b37,
    roughness: 0.8,
    side: THREE.DoubleSide,
  })

  const mesh = new THREE.InstancedMesh(shape, mat, GRASS_COUNT)
  const dummy = new THREE.Object3D()
  const color = new THREE.Color()
  const rand = seededRandom(123)

  for (let i = 0; i < GRASS_COUNT; i++) {
    const x = (rand() - 0.5) * SPREAD * 2
    const z = (rand() - 0.5) * SPREAD * 2
    const y = heightAt(x, z)
    if (y < -1) { // skip water
      dummy.position.set(0, -9999, 0)
    } else {
      const scale = 0.8 + rand() * 0.8
      dummy.position.set(x, y, z)
      dummy.rotation.y = rand() * Math.PI * 2
      dummy.scale.set(scale, scale + rand() * 0.5, scale)
    }
    dummy.updateMatrix()
    mesh.setMatrixAt(i, dummy.matrix)
    color.setHSL(0.28 + rand() * 0.08, 0.5 + rand() * 0.3, 0.25 + rand() * 0.15)
    mesh.setColorAt(i, color)
  }

  mesh.instanceMatrix.needsUpdate = true
  if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
  mesh.castShadow = true
  mesh.receiveShadow = true
  return mesh
}

function createTrees(heightAt: (x: number, z: number) => number): THREE.Group {
  const group = new THREE.Group()
  const rand = seededRandom(456)

  // Trunk
  const trunkGeo = new THREE.CylinderGeometry(0.15, 0.25, 2, 6)
  trunkGeo.translate(0, 1, 0)
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x5c3d2e, roughness: 0.9 })
  const trunks = new THREE.InstancedMesh(trunkGeo, trunkMat, TREE_COUNT)

  // Canopy
  const canopyGeo = new THREE.SphereGeometry(1.2, 8, 6)
  canopyGeo.translate(0, 2.8, 0)
  const canopyMat = new THREE.MeshStandardMaterial({ color: 0x2d6b30, roughness: 0.8 })
  const canopies = new THREE.InstancedMesh(canopyGeo, canopyMat, TREE_COUNT)

  const dummy = new THREE.Object3D()
  const color = new THREE.Color()

  for (let i = 0; i < TREE_COUNT; i++) {
    const x = (rand() - 0.5) * SPREAD * 2
    const z = (rand() - 0.5) * SPREAD * 2
    const y = heightAt(x, z)
    if (y < 0) {
      dummy.position.set(0, -9999, 0)
    } else {
      const s = 0.7 + rand() * 0.8
      dummy.position.set(x, y, z)
      dummy.rotation.y = rand() * Math.PI * 2
      dummy.scale.set(s, s + rand() * 0.4, s)
    }
    dummy.updateMatrix()
    trunks.setMatrixAt(i, dummy.matrix)
    canopies.setMatrixAt(i, dummy.matrix)
    color.setHSL(0.28 + rand() * 0.1, 0.4 + rand() * 0.3, 0.2 + rand() * 0.15)
    canopies.setColorAt(i, color)
  }

  trunks.instanceMatrix.needsUpdate = true
  canopies.instanceMatrix.needsUpdate = true
  if (canopies.instanceColor) canopies.instanceColor.needsUpdate = true

  trunks.castShadow = true
  canopies.castShadow = true
  canopies.receiveShadow = true

  group.add(trunks)
  group.add(canopies)
  return group
}

export interface VegetationResult {
  group: THREE.Group
  dispose: () => void
}

export function createVegetation(heightAt: (x: number, z: number) => number): VegetationResult {
  const group = new THREE.Group()
  const grass = createGrass(heightAt)
  const trees = createTrees(heightAt)
  group.add(grass)
  group.add(trees)

  return {
    group,
    dispose() {
      grass.geometry.dispose()
      ;(grass.material as THREE.Material).dispose()
      trees.traverse((child) => {
        if (child instanceof THREE.InstancedMesh) {
          child.geometry.dispose()
          ;(child.material as THREE.Material).dispose()
        }
      })
    },
  }
}
