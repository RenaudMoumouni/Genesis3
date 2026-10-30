# Nature Asset Licenses

All third-party assets shipped in this directory are published under CC0 1.0.
They may be copied, modified, and used commercially without attribution.
Attribution is retained here for provenance and reproducibility; each row links
to its authoritative source.

| Shipped files | Source | Author(s) | Processing |
| --- | --- | --- | --- |
| `nature/broadleaf-near.glb`, `nature/broadleaf-far.glb` | [Jacaranda Tree](https://polyhaven.com/a/jacaranda_tree) | Rico Cilliers (asset), Rob Tuytel (guidance) | Geometry simplified to 40,580 / 29,697 triangles; embedded textures converted to WebP at 1024 / 512 px. |
| `nature/conifer-near.glb`, `nature/conifer-far.glb` | [Fir Sapling Medium](https://polyhaven.com/a/fir_sapling_medium) | Rob Tuytel (photography), Rico Cilliers (modeling) | Geometry simplified to 35,053 / 7,952 triangles; embedded textures converted to WebP at 1024 / 512 px. |
| `nature/grass-clumps.glb` | [Grass Medium 01](https://polyhaven.com/a/grass_medium_01) | Rob Tuytel (photography), Rico Cilliers (modeling) | Geometry simplified to 12,362 triangles; embedded textures converted to 1024 px WebP. |
| `nature/mossy-rocks.glb` | [Rock Moss Set 01](https://polyhaven.com/a/rock_moss_set_01) | Kless Gyzen | Geometry simplified to 18,927 triangles; embedded textures converted to 1024 px WebP. |
| `textures/leafy-grass-*.jpg` | [Leafy Grass](https://polyhaven.com/a/leafy_grass) | Charlotte Baglioni | 1K color, normal, and roughness maps. |
| `textures/forest-ground-*.jpg` | [Forest Ground 04](https://polyhaven.com/a/forest_ground_04) | Rob Tuytel (photography/processing), Rico Cilliers (adjustment) | 1K color, normal, and roughness maps. |
| `environment/kloofendal-partly-cloudy-1k.hdr` | [Kloofendal 48d Partly Cloudy (Pure Sky)](https://polyhaven.com/a/kloofendal_48d_partly_cloudy_puresky) | Greg Zaal (original), Jarod Guest (sky edits) | 1K HDR environment map. |
| `creatures/deer.glb` | [Ultimate Animated Animal Pack](https://quaternius.com/packs/ultimateanimatedanimals.html) | Quaternius | CC0 source; six required clips retained, seven materials/primitives consolidated to one. See `creatures/LICENSE.md`. |

The nature GLBs were processed with `@gltf-transform/cli` 4.5.1; the deer uses
the pinned reproducible scripts under `frontend/tools/`. Geometry remains
uncompressed so the browser does not need Draco or Meshopt decoders. Khronos
validation reports no errors; it only notes that tangent space for normal maps
will be generated at runtime, which Three.js supports.
