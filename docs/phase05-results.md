# Phase 0.5 Visual Realism Results

## Outcome

Phase 0.5 replaces the placeholder spheres and flat-colour landscape with an
asset-backed mixed woodland and three carved water bodies. The deterministic
Python engine and WebSocket v1 contract are unchanged. Canonical water
geography lives in `shared/world/water-bodies.json`; terrain carving,
polygonal water, spatial queries, and vegetation exclusion all consume it.

## Before and After

| Phase 0 | Phase 0.5 |
| --- | --- |
| Uniform material, spherical canopies, procedural blade triangles, flat water and sky color. | Clustered Jacaranda/fir silhouettes, real grass and mossy rocks, tiled PBR ground, animated normal-mapped water, HDR sky and image-based lighting. |
| ![Phase 0](screenshots/phase0-full-ui.png) | ![Phase 0.5 polished trees](screenshots/phase05-polish/trees.png) |

![Direct Phase 0 / Phase 0.5 comparison](screenshots/phase05-polish/before-after.png)

Additional validation views:

- [Panorama](screenshots/phase05-polish/panorama.png)
- [Corrected tree crowns](screenshots/phase05-polish/trees.png)
- [Main lake](screenshots/phase05-polish/main-lake.png)
- [Secondary pond](screenshots/phase05-polish/secondary-pond.png)
- [Preserved southwest pond](screenshots/phase05-polish/legacy-pond.png)
- [All three water bodies](screenshots/phase05-polish/three-water-bodies.png)

## Water Geography

Coordinates are metres in a right-handed frame centred on the 200 x 200 m
terrain (`x` east, `y` up, `z` south). Contours are counter-clockwise absolute
`[x, z]` pairs.

| ID | Type | Approx. footprint | Water surface elevation | Max depth | Inner / outer shore |
| --- | --- | ---: | ---: | ---: | ---: |
| `legacy-southwest-pond` | pond | 11.3 x 8.8 m | -1.35 m | 1.2 m | 1.8 / 3 m |
| `central-valley-lake` | lake | 45.3 x 28.4 m | 0.65 m | 3.8 m | 4 / 10 m |
| `northeast-meadow-pond` | pond | 22.8 x 17.5 m | 0.55 m | 2 m | 2.5 / 5 m |

The indexed terrain grid keeps the original spacing globally and inserts
0.5 m coordinate lines only inside water-and-shore bounds. This produces
continuous shared vertices without cracks or T-junctions. Smoothed canonical
contours keep every shoreline segment at or below 3.5 m.

## Assets and Licenses

The 19.4 MB shipped art package uses only Poly Haven assets under CC0 1.0:
Jacaranda Tree, Fir Sapling Medium, Grass Medium 01, Rock Moss Set 01, Leafy
Grass, Forest Ground 04, and Kloofendal 48d Partly Cloudy. Exact authors,
canonical URLs, output files, and transformations are recorded in
[`frontend/public/assets/ASSET_LICENSES.md`](../frontend/public/assets/ASSET_LICENSES.md).
All six final GLBs pass Khronos validation with no errors.

## Verification

- Backend: `py -3.12 -m pytest tests/ -v` — **29 passed**.
- Frontend: `npm test -- --run` — **47 passed** across 10 files.
- Production: `npm run build` — passed; 764.28 kB JS (206.71 kB gzip), with
  Vite's existing large-chunk warning.
- Browser: Edge/Chromium loaded all 47 textures, connected to WebSocket v1,
  preserved simulation controls, and rendered every water body from close,
  oblique, and whole-world views. No water/terrain piercing was observed.

## Performance Measurement

Measured on the same forest view with a 1920 x 1080 browser window using
`?stats=1&view=trees&quality=<preset>` (internal canvas 1660 x 1036):

| Preset | FPS | Draw calls | Renderer triangles |
| --- | ---: | ---: | ---: |
| low | 5.5 | 81 | 3,095,650 |
| medium | 3.5 | 112 | 8,787,236 |
| high | 2.5 | 112 | 13,539,447 |

Medium visible-category breakdown before shadow-pass duplication: terrain
214,984; trees 3,510,105; grass 203,010; rocks 85,486; water 110. The renderer
total is higher because shadow-casting geometry is rendered again. Detailed
view and preset samples are stored beside the screenshots in `stats.json` and
`preset-stats.json`.

The three entries in `preset-stats.json` were captured with the matching
`quality=low`, `quality=medium`, and `quality=high` query values. Their
increasing vegetation counts and renderer triangle totals also match the
preset density and visibility budgets. Counts remain camera-dependent because
distance culling is evaluated from the selected view.

The available browser reported Intel UHD Graphics via ANGLE/D3D11, not the
target RTX A2000, and automation throttling adds substantial overhead. These
FPS values are evidence of preset ordering only, not A2000 performance.
Draw-call and triangle counters are reliable; the 60 FPS acceptance target
still requires a foreground run on the actual A2000.

### RTX A2000 check

1. Start the backend with `uvicorn genesis.main:app --port 8001 --app-dir
   backend`, start the frontend with `cd frontend && npm run dev`, then close
   other GPU-heavy applications.
2. Open `http://localhost:5173/?stats=1&view=trees&quality=medium` in a normal,
   foreground browser window at 1920 x 1080.
3. Wait for all assets to load and for the FPS value to stabilize for at least
   30 seconds. Confirm the overlay's `GPU` line names the RTX A2000; otherwise,
   assign the browser to **High performance** in Windows Graphics settings and
   restart it.
4. Record the FPS, frame time, calls, triangles, viewport, and GPU line. Repeat
   with `quality=low` and `quality=high` without moving the camera.

Use the medium result for the 60 FPS acceptance check. Avoid DevTools,
automation, minimized windows, and background tabs during measurement because
browsers may throttle them.

### RTX A2000 result

Final foreground validation on the NVIDIA RTX A2000 reached **60 FPS** at an
1808 x 1137 viewport with the medium preset, approximately 7.87 million
renderer triangles, and 111 draw calls. This supersedes the earlier Intel UHD
FPS sample for acceptance; that sample remains useful only for preset ordering.

## Remaining Limitations

- Complete composite trees increase the medium renderer count from the earlier
  incomplete 3.17 M capture to 8.79 M; this is the cost of displaying trunks,
  branches, and foliage together instead of one sub-mesh per tree.
- Distant tree transitions use bucketed instancing, so LOD changes can be
  visible during fast camera movement.
- Distribution is a replaceable frontend visual layout, not Phase 1 ecology.
- Water uses environment lighting and scrolling normals, without planar
  reflections or refraction passes.

## Future Visual Work

Keep these improvements outside Phase 0.5 and assess them before any later
visual pass:

- increase foliage density without excessive alpha overdraw;
- make the terrain more verdant while preserving natural material variation;
- improve the simplified water appearance without expensive mirror reflections.
