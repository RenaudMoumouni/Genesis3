# Phase 2 Deer Asset Report

## Provenance and license

The runtime deer comes from Quaternius' official [Ultimate Animated Animal
Pack](https://quaternius.com/packs/ultimateanimatedanimals.html), published
under CC0 1.0. The inspected source and license hashes are recorded in
`frontend/public/assets/creatures/LICENSE.md`. The optimization is reproducible:

```bash
cd frontend
npm run asset:deer:optimize -- --input path/to/Deer.gltf
npm run asset:deer:verify
```

## Measured structure

| Metric | Inspected source | Runtime GLB |
| --- | ---: | ---: |
| Bytes | 3,288,813 | 944,240 |
| Triangles | 2,098 | 2,098 |
| Render vertices | 6,294 | 6,294 |
| Upload vertices | 4,278 | 4,278 |
| Skinned primitives | 7 | 1 |
| Materials | 7 | 1 |
| Skins | 1 | 1 |
| Animation clips | 13 | 6 |
| Expected draw calls for 10 deer | 70 | 10 |

The bounds remain `(-0.72949, -0.01311, -1.6422)` to
`(0.72949, 4.26098, 2.75512)` metres. Retained clips are `Death`, `Eating`,
`Idle`, `Idle_2`, `Idle_Headlow`, and `Walk`, with their original durations.
The output is 71.3% smaller while preserving geometry, skinning, appearance,
and required animation data.

The verifier loads the optimized file with both glTF Transform and Three.js'
`GLTFLoader`. It rejects missing clips or skin, non-finite bounds, extra
materials/primitives, or a triangle increase. No Draco or Meshopt dependency is
required at runtime.
