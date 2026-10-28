# Phase 0.5 Visual Realism Results

## Outcome

Phase 0.5 replaces the placeholder spheres and flat-color landscape with an
asset-backed mixed woodland. The deterministic Python engine and WebSocket v1
contract are unchanged. Frontend placement remains deterministic, but now sits
behind `VegetationLayout`, so future Python biome/resource data can replace the
producer without rewriting the renderer.

## Before and After

| Phase 0 | Phase 0.5 |
| --- | --- |
| Uniform material, spherical canopies, procedural blade triangles, flat water and sky color. | Clustered Jacaranda/fir silhouettes, real grass and mossy rocks, tiled PBR ground, animated normal-mapped water, HDR sky and image-based lighting. |
| ![Phase 0](screenshots/phase0-full-ui.png) | ![Phase 0.5 overview](screenshots/phase05-overview.jpg) |

Additional validation views:

- [Forest-level view](screenshots/phase05-forest.jpg)
- [Ground and canopy detail](screenshots/phase05-ground-detail.jpg)

## Assets and Licenses

The 19.4 MB shipped art package uses only Poly Haven assets under CC0 1.0:
Jacaranda Tree, Fir Sapling Medium, Grass Medium 01, Rock Moss Set 01, Leafy
Grass, Forest Ground 04, and Kloofendal 48d Partly Cloudy. Exact authors,
canonical URLs, output files, and transformations are recorded in
[`frontend/public/assets/ASSET_LICENSES.md`](../frontend/public/assets/ASSET_LICENSES.md).
All six final GLBs pass Khronos validation with no errors.

## Verification

- Backend: `python -m pytest tests/ -q` — **29 passed**.
- Frontend: `npm test -- --run` — **17 passed** across 6 files.
- Production: `npm run build` — passed; 730.58 kB JS (196.54 kB gzip), with
  Vite's existing large-chunk warning.
- Browser: Edge loaded the real assets, connected to WebSocket v1, paused the
  simulation (button changed to Play), selected 2x speed, resized correctly,
  and produced no application console errors or warnings.

## Performance Measurement

Measured from the stable initial medium-quality view using `?stats=1`:

| Metric | Result |
| --- | ---: |
| Draw calls | 77 |
| Visible triangles | 3,169,484 |
| Geometries / textures | 61 / 47 |
| Internal viewport | 1798 × 1108 |
| Reported GPU | Intel UHD Graphics (Direct3D 11 via ANGLE) |
| Rolling FPS | 1.5 FPS |

The available automated Edge tab did **not** run on the target RTX A2000 and
was background-throttled: it stayed near 1 FPS while scene load varied from
1.2 M to 12 M triangles. The FPS value is therefore recorded as an honest
environment result, not evidence of RTX A2000 performance. Draw calls and
triangles are reliable renderer counters; the 60 FPS target still requires a
foreground 1080p run on the A2000.

## Remaining Limitations

- No measured RTX A2000 result is available yet; foliage alpha overdraw is the
  primary GPU risk.
- Distant tree transitions use bucketed instancing, so LOD changes can be
  visible during fast camera movement.
- Distribution is a replaceable frontend visual layout, not Phase 1 ecology.
- Water uses environment lighting and scrolling normals, without planar
  reflections or refraction passes.
