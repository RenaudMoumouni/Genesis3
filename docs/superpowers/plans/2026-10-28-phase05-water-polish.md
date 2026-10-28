# Phase 0.5 Water and Visual Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver three shared, visibly integrated water bodies with carved natural banks, healthier vegetation, greener terrain, balanced lighting, tests, performance measurements, and real-browser evidence.

**Architecture:** A framework-neutral JSON file is the sole water geography source. Pure TypeScript spatial queries validate and expose it to terrain carving, adaptive terrain tessellation, polygonal water rendering, and vegetation exclusion. Existing Three.js scene ownership, Python authority, and WebSocket protocol v1 remain unchanged.

**Tech Stack:** JSON, Vue 3, TypeScript, Three.js, Vitest, Vite, Python 3.12/pytest verification

**Spec:** `docs/superpowers/specs/2026-10-28-phase05-water-polish-design.md`

## Global Constraints

- Keep branch `feat/phase05-visual-realism`; do not merge to `main`.
- Do not modify the Python simulation model or WebSocket protocol v1.
- Use metres in the documented right-handed `x/east, y/up, z/south` coordinate system.
- Keep `shared/world/water-bodies.json` independent of Three.js and Python.
- Preserve deterministic generation and all simulation controls.
- Add no dependency; reuse Three.js, Vitest, and current asset pipeline.
- Do not implement hydration, ecology, animals, or any Phase 1 system.

## Review Focus

- Polygon edge and vertex membership must be stable, not flicker between land and water; pin boundary behavior in Task 1.
- Invalid or overlapping shore geography must fail at load time with a useful error; pin every validation class in Task 1.
- Basin carving must never raise pre-existing terrain or expose ground above water inside a contour; pin both cases in Task 2.
- Adaptive shore refinement must remain bounded and retain valid normals/UVs/indexes; pin spacing and triangle budget in Task 2.
- Asynchronous asset replacement must not move vegetation back onto water or leak old scene resources; pin shared-layout reuse and disposal through Tasks 3–5.

---

### Task 1: Canonical Water Geography and Spatial Queries

**Files:**
- Create: `shared/world/water-bodies.json`
- Create: `frontend/src/scene/WaterBodies.ts`
- Create: `frontend/src/scene/WaterBodies.test.ts`

**Interfaces:**
- Produces: `WaterBody`, `WATER_BODIES`, `validateWaterBodies(data)`, `pointInPolygon(x, z, contour)`, `signedDistanceToContour(x, z, contour)`, `waterBodyAt(x, z)`, `isAquaticAt(x, z)`, and `distanceToNearestWater(x, z)`.
- Produces three IDs: `legacy-southwest-pond`, `central-valley-lake`, and `northeast-meadow-pond`.

- [ ] **Step 1: Write failing canonical-data and geometry tests**

  Assert three stable, distinct bodies; allowed types; positive depth/shore widths; non-zero counter-clockwise contours; point, edge, and vertex membership; signed distance is negative inside/zero on the boundary/positive outside; no self-intersection; bounds including outer shore; no polygon or shore overlap; deterministic repeated queries; and rejection messages for malformed fixtures covering each Review Focus case.

- [ ] **Step 2: Run `cd frontend && npm test -- WaterBodies.test.ts --run`**

  Expected: FAIL because the module and JSON do not exist.

- [ ] **Step 3: Add the JSON dataset and minimal pure validator/query module**

  Use absolute `[x, z]` pairs and the approved approximate footprints/elevations. Validate imported unknown data once at module load; use ray casting plus point-on-segment boundary inclusion and segment-distance calculations. No Three.js imports.

- [ ] **Step 4: Re-run the focused test**

  Expected: PASS.

- [ ] **Step 5: Commit `feat: add canonical water geography`**

### Task 2: Deterministic Basin Carving and Local Shore Refinement

**Files:**
- Modify: `frontend/src/scene/Terrain.ts`
- Modify: `frontend/src/scene/Terrain.test.ts`

**Interfaces:**
- Consumes: Task 1 water bodies and spatial distances.
- Produces: `baseHeightAt(x, z)`, carved `heightAt(x, z)`, existing `slopeAt(x, z)`, and `createTerrainGeometry()`.

- [ ] **Step 1: Write failing carving and mesh tests**

  Assert Phase 0 heights remain exact outside all bank zones; each body centre is submerged toward its specified maximum depth; contour terrain is below surface; outer banks progress monotonically where the base permits; carving never raises base terrain; repeated queries match; local shore vertex spacing is at most `0.5 m`; geometry has finite positions/normals/UVs and stays below `250,000` triangles.

- [ ] **Step 2: Run `cd frontend && npm test -- Terrain.test.ts --run`**

  Expected: FAIL for missing carving and geometry interface.

- [ ] **Step 3: Implement carving and a bounded non-uniform terrain grid**

  Keep the 128-segment coordinate grid globally. Add sorted `0.5 m` coordinate lines only inside each contour-plus-outer-shore bounding box, then build indexed triangles, UVs, colours, and normals. Blend from unchanged base terrain through the outer bank to a submerged shelf and maximum depth using smoothstep; always return `Math.min(base, carved)`.

- [ ] **Step 4: Re-run Terrain and WaterBodies tests**

  Expected: PASS.

- [ ] **Step 5: Commit `feat: carve water basins into terrain`**

### Task 3: Polygonal Water Surfaces

**Files:**
- Modify: `frontend/src/scene/Water.ts`
- Create: `frontend/src/scene/Water.test.ts`
- Modify: `frontend/src/scene/SceneManager.ts`

**Interfaces:**
- Consumes: Task 1 exact contours and elevations.
- Changes: `WaterResult.mesh` to `WaterResult.group` containing one named mesh per body.
- Preserves: `update(deltaSeconds)` and `dispose()`.

- [ ] **Step 1: Write failing water-render tests**

  Assert one mesh per canonical body, matching names/elevations, organic `ShapeGeometry` rather than a rectangular world plane, shared coherent material policy, animated normal offsets, and complete geometry/material/texture disposal.

- [ ] **Step 2: Run `cd frontend && npm test -- Water.test.ts --run`**

  Expected: FAIL because the current result is one 200 m plane.

- [ ] **Step 3: Build exact-contour water meshes and update scene callers**

  Use `THREE.ShapeGeometry`, rotate into the XZ plane, place each surface at `surfaceElevationM`, retain inexpensive scrolling normals, and update initial/asset replacement/removal paths to add `group`.

- [ ] **Step 4: Run focused Water and SceneManager tests**

  Expected: PASS.

- [ ] **Step 5: Commit `feat: render polygonal water bodies`**

### Task 4: Shared Vegetation Exclusion and Natural Distribution

**Files:**
- Modify: `frontend/src/scene/VegetationLayout.ts`
- Modify: `frontend/src/scene/VegetationLayout.test.ts`
- Modify: `frontend/src/scene/SceneManager.ts`

**Interfaces:**
- Consumes: Task 1 `isAquaticAt` and distance-to-water query through `TerrainSampler`.
- Produces: the existing deterministic `VegetationLayout` with no tree/grass/rock inside water or required dry shore exclusion.

- [ ] **Step 1: Replace water-level tests with failing spatial exclusion tests**

  Assert same-seed equality, different-seed inequality, all instance coordinates use carved heights, none lies in a contour, trees stay outside the outer bank, suitable grass may approach dry banks, rocks avoid submerged ground, and existing spacing/slope rules remain.

- [ ] **Step 2: Run `cd frontend && npm test -- VegetationLayout.test.ts --run`**

  Expected: FAIL while `TerrainSampler` still has one global water level.

- [ ] **Step 3: Route eligibility through the shared water queries**

  Remove `waterLevel`; add `isAquaticAt(x, z)` and `distanceToWater(x, z)`. Pass canonical functions once from `SceneManager`; keep layout reuse during asynchronous asset replacement.

- [ ] **Step 4: Re-run vegetation-layout and scene tests**

  Expected: PASS.

- [ ] **Step 5: Commit `feat: align vegetation with water geography`**

### Task 5: Foliage, Ground, Lighting, and Render Statistics

**Files:**
- Modify: `frontend/src/scene/Vegetation.ts`
- Modify: `frontend/src/scene/Vegetation.test.ts`
- Modify: `frontend/src/scene/Terrain.ts`
- Modify: `frontend/src/scene/Terrain.test.ts`
- Modify: `frontend/src/scene/Sky.ts`
- Modify: `frontend/src/scene/SceneManager.ts`
- Modify: `frontend/src/scene/SceneManager.test.ts`

**Interfaces:**
- Preserves: low/medium/high public presets and existing asset keys.
- Produces: `configureFoliageMaterial(material)` and a per-category triangle breakdown displayed by the existing `?stats=1` overlay.

- [ ] **Step 1: Write failing visual-policy tests**

  Assert foliage keeps `DoubleSide`, no forced `alphaTest = 0.25`, alpha-hash/depth-write settings are deliberate, quality preset ordering remains monotonic, damp banks/meadows/rock colours are distinct deterministic greens/earth, and triangle categorisation totals terrain/trees/grass/rocks/water without changing renderer totals.

- [ ] **Step 2: Run the affected frontend tests**

  Expected: FAIL on the old sparse-leaf and grey palette policy.

- [ ] **Step 3: Apply the smallest visual corrections**

  Configure leaf cards once without destructive cutoffs; modestly increase broadleaf scale/density only if needed; colour terrain using height, slope, deterministic variation, and water distance; raise hemisphere/environment fill and exposure slightly; tag render groups and extend stats text with category triangles. Keep shadows and LOD budgets preset-specific.

- [ ] **Step 4: Run all frontend tests and production build**

  Run: `cd frontend && npm test -- --run` then `cd frontend && npm run build`.

  Expected: all tests PASS and build succeeds with no TypeScript errors.

- [ ] **Step 5: Commit `fix: restore healthy temperate landscape`**

### Task 6: Full Regression and Real-Browser Acceptance

**Files:**
- Create: `docs/screenshots/phase05-polish/panorama.png`
- Create: `docs/screenshots/phase05-polish/trees.png`
- Create: `docs/screenshots/phase05-polish/main-lake.png`
- Create: `docs/screenshots/phase05-polish/secondary-pond.png`
- Create: `docs/screenshots/phase05-polish/three-water-bodies.png`
- Create: `docs/screenshots/phase05-polish/before-after.png`
- Modify: `docs/phase05-visual-validation.md`

**Interfaces:**
- Consumes: completed renderer and `?stats=1` overlay.
- Produces: reproducible test/build results, adapter-specific FPS/calls/triangles and visual evidence.

- [ ] **Step 1: Run complete automated regression**

  Run `python -m pytest tests/ -v`, `cd frontend && npm test -- --run`, and `cd frontend && npm run build`. Record exact counts and failures; do not continue to acceptance with a failed check.

- [ ] **Step 2: Launch backend and frontend on their documented ports**

  Use `uvicorn genesis.main:app --port 8001 --app-dir backend` and `cd frontend && npm run dev -- --host 127.0.0.1`.

- [ ] **Step 3: Inspect multiple camera angles in a real browser**

  Verify each of the three bodies from a close and oblique angle, one panorama locating all three, corrected close foliage, gradual banks, no terrain/water intersections, controls and WebSocket state, clean console, and loaded CC0 assets.

- [ ] **Step 4: Capture the six required views and performance samples**

  Save the named PNGs after assets settle. Measure FPS/calls/triangles at 1080p for low/medium/high when practical, include per-category triangles and actual GPU, and state clearly if the adapter is not an RTX A2000.

- [ ] **Step 5: Update validation documentation and inspect the final diff**

  Compare Phase 0/previous Phase 0.5 with the polished result; list dimensions, asset licences (unchanged unless files changed), limitations, and verify no backend/protocol source changed.

- [ ] **Step 6: Commit `docs: validate polished Phase 0.5 landscape`**

