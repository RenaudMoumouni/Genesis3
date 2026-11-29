import { mkdir, writeFile } from 'node:fs/promises'
import { dirname, resolve } from 'node:path'
import { NodeIO } from '@gltf-transform/core'
import { joinPrimitives, palette, prune, resample } from '@gltf-transform/functions'

const inputFlag = process.argv.indexOf('--input')
if (inputFlag < 0 || !process.argv[inputFlag + 1]) {
  throw new Error('Usage: npm run asset:deer:optimize -- --input <source.gltf>')
}

const input = resolve(process.argv[inputFlag + 1])
const output = resolve('public/assets/creatures/deer.glb')
const io = new NodeIO()
const document = await io.read(input)
const required = new Set(['Death', 'Eating', 'Idle', 'Idle_2', 'Idle_Headlow', 'Walk'])

for (const animation of document.getRoot().listAnimations()) {
  if (!required.has(animation.getName())) animation.dispose()
}

await document.transform(
  palette({ min: 2 }),
  resample(),
)
for (const mesh of document.getRoot().listMeshes()) {
  const primitives = mesh.listPrimitives()
  if (primitives.length < 2) continue
  const joined = joinPrimitives(primitives)
  for (const primitive of primitives) primitive.dispose()
  mesh.addPrimitive(joined)
}
await document.transform(prune())

await mkdir(dirname(output), { recursive: true })
await writeFile(output, await io.writeBinary(document))
console.log(output)
