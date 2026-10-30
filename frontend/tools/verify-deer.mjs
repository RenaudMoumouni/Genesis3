import { createHash } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import { NodeIO } from '@gltf-transform/core'
import { inspect } from '@gltf-transform/functions'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'

const SOURCE_SHA256 = 'B8AFD0647E7A74332CE802C8326DFEFE1A2B76DA67AB925A631AADDB5AE9BDD4'
const REQUIRED_CLIPS = ['Death', 'Eating', 'Idle', 'Idle_2', 'Idle_Headlow', 'Walk']
const path = resolve(process.argv[2] ?? 'public/assets/creatures/deer.glb')
const bytes = await readFile(path)
const hash = createHash('sha256').update(bytes).digest('hex').toUpperCase()
const document = await new NodeIO().read(path)
const report = inspect(document)
const root = document.getRoot()
const animationNames = root.listAnimations().map((animation) => animation.getName())
const triangles = report.meshes.properties.reduce((total, mesh) => total + mesh.glPrimitives, 0)
const vertices = report.meshes.properties.reduce((total, mesh) => total + mesh.vertices, 0)
const primitives = report.meshes.properties.reduce((total, mesh) => total + mesh.meshPrimitives, 0)
const bounds = report.scenes.properties.flatMap((scene) => [...scene.bboxMin, ...scene.bboxMax])

assert(root.listSkins().length === 1, 'expected exactly one skin')
assert(REQUIRED_CLIPS.every((name) => animationNames.includes(name)), 'required animation missing')
assert(bounds.length > 0 && bounds.every(Number.isFinite), 'bounds must be finite')
assert(triangles > 0 && triangles <= 2_098, 'triangle count exceeds inspected source')
assert(root.listMaterials().length > 0, 'at least one material is required')

if (hash === SOURCE_SHA256) {
  assert(triangles === 2_098, 'source triangle count changed')
  assert(primitives === 7, 'source primitive count changed')
  assert(root.listMaterials().length === 7, 'source material count changed')
  assert(animationNames.length === 13, 'source animation count changed')
} else {
  assert(primitives === 1, 'optimized asset must contain one primitive')
  assert(root.listMaterials().length === 1, 'optimized asset must contain one material')
  assert(animationNames.length === REQUIRED_CLIPS.length, 'optimized asset contains unused clips')
  await parseWithThree(bytes)
}

const result = {
  path,
  sha256: hash,
  bytes: bytes.byteLength,
  triangles,
  vertices,
  renderVertices: report.scenes.properties.reduce((total, scene) => total + scene.renderVertexCount, 0),
  uploadVertices: report.scenes.properties.reduce((total, scene) => total + scene.uploadVertexCount, 0),
  primitives,
  materials: root.listMaterials().length,
  skins: root.listSkins().length,
  animations: report.animations.properties.map(({ name, duration }) => ({ name, duration })),
  bounds: report.scenes.properties.map(({ bboxMin, bboxMax }) => ({ min: bboxMin, max: bboxMax })),
  expectedDrawCallsForTen: primitives * 10,
}
console.log(JSON.stringify(result, null, 2))

function assert(condition, message) {
  if (!condition) throw new Error(message)
}

async function parseWithThree(buffer) {
  globalThis.self ??= globalThis
  globalThis.createImageBitmap ??= async () => ({ width: 1, height: 1, close() {} })
  const arrayBuffer = buffer.buffer.slice(buffer.byteOffset, buffer.byteOffset + buffer.byteLength)
  await new Promise((resolveParse, reject) => {
    new GLTFLoader().parse(arrayBuffer, '', resolveParse, reject)
  })
}
