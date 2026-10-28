# Genesis 3 Phase 0.5 Visual Realism Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver a visibly credible, optimized mixed woodland in the existing Three.js viewport without changing Python simulation behavior or WebSocket protocol v1.

**Architecture:** Keep `SceneManager` as renderer owner. Add a pure data layout boundary between procedural ecological placement and Three.js rendering, a shared asset loader, optimized CC0 deliverables, and optional performance instrumentation. The backend changes only to reject invalid speed commands safely.

**Tech Stack:** Python 3.12, FastAPI, Pydantic, pytest; Vue 3, TypeScript, Three.js r186, Pinia, Vite, Vitest; glTF Transform CLI; Poly Haven CC0 assets.

**Spec:** `docs/superpowers/specs/2026-10-28-genesis3-phase05-visual-realism-design.md`

## Global Constraints

- Preserve the deterministic Python engine and protocol version 1.
- Do not add Phase 1 ecology, animals, resources, genetics, or PyTorch.
- Use only verifiable CC0 art assets and document every transformed deliverable.
- Ship no raw 4K/8K or multi-million-triangle source asset.
- Medium quality targets 60 FPS at 1080p on RTX A2000 4 GB.
- Real-browser validation and representative screenshots are mandatory.
- All Three.js resources, observers, timers, and animation frames must be disposed.

## Review Focus

1. A `set_speed` command with missing, NaN, infinite, or non-positive value returns an error and leaves the engine running.
2. The same vegetation seed and terrain sampler produce identical transforms; a different seed changes them.
3. No tree or grass instance is placed below water or above its species slope limit, and tree spacing is enforced.
4. An unavailable optional asset selects a visible fallback and does not reject overall scene creation.
5. Repeated viewport mount/unmount and panel resizing leave no RAF, observer, WebGL resource, or stale canvas resolution.

---

### Task 1: Protocol Boundary Regression

**Files:**
- Modify: `backend/genesis/protocol/messages.py`
- Modify: `backend/genesis/main.py`
- Test: `tests/test_protocol.py`
- Test: `tests/test_engine.py`

**Interfaces:**
- Consumes: existing `CommandMsg`, `parse_client_message()`, and `SimulationEngine.enqueue()`.
- Produces: validated finite `set_speed` values greater than zero; protocol v1 remains unchanged.

- [ ] Write failing protocol tests for missing, `NaN`, infinite, zero, and negative `set_speed` values.
- [ ] Run `\.venv\Scripts\python.exe -m pytest tests/test_protocol.py -v` and confirm the new cases fail.
- [ ] Add the smallest Pydantic validation that requires a finite positive value only when `action == "set_speed"`.
- [ ] Simplify the WebSocket handler to enqueue the already validated value without a `None` path.
- [ ] Run the protocol and engine tests, then the full backend suite.
- [ ] Commit as `fix: validate simulation speed commands`.

### Task 2: Frontend Test Harness and Ecological Layout Boundary

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`
- Create: `frontend/src/scene/VegetationLayout.ts`
- Create: `frontend/src/scene/VegetationLayout.test.ts`
- Modify: `frontend/src/scene/Terrain.ts`

**Interfaces:**
- Consumes: `heightAt(x: number, z: number): number`.
- Produces: `TerrainSampler { heightAt(x,z): number; slopeAt(x,z): number; waterLevel: number }`, `VegetationInstance`, `VegetationLayout`, and `createProceduralVegetationLayout(sampler, seed): VegetationLayout`.

- [ ] Install Vitest and add `npm test -- --run` support.
- [ ] Write failing tests for determinism, seed variation, water exclusion, slope limits, minimum tree spacing, and empty eligible terrain.
- [ ] Run the focused Vitest file and confirm failure before implementation.
- [ ] Add `slopeAt()` using centered height samples without changing `heightAt()` output.
- [ ] Implement deterministic clustered layout generation with data-only transforms and species identifiers.
- [ ] Run focused tests and `npm run build`.
- [ ] Commit as `feat: isolate deterministic vegetation layout`.

### Task 3: CC0 Asset Pipeline and Provenance

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`
- Create: `frontend/public/assets/nature/*.glb`
- Create: `frontend/public/assets/textures/*`
- Create: `frontend/public/assets/environment/*`
- Create: `frontend/public/assets/ASSET_LICENSES.md`

**Interfaces:**
- Consumes: Poly Haven source downloads listed by the spec.
- Produces: browser-ready broadleaf, conifer, grass, and rock GLBs; 1K/2K PBR textures; 1K HDR environment; provenance document.

- [ ] Add `@gltf-transform/cli` as a development dependency.
- [ ] Download only the required CC0 source files and record canonical URLs/authors before transformation.
- [ ] Select or generate low/medium LOD deliverables, merge compatible materials, prune unused data, and resize textures to 1K or 2K.
- [ ] Run glTF validation/inspection and record triangle, material, texture, and file-size totals in the license document.
- [ ] Verify every shipped binary has a provenance entry and no source-resolution file is present.
- [ ] Commit as `assets: add optimized CC0 woodland set`.

### Task 4: Shared Asset Loader and Environment Lighting

**Files:**
- Create: `frontend/src/scene/AssetLoader.ts`
- Create: `frontend/src/scene/AssetLoader.test.ts`
- Modify: `frontend/src/scene/Sky.ts`
- Modify: `frontend/src/scene/SceneManager.ts`

**Interfaces:**
- Consumes: optimized URLs from Task 3 and `THREE.WebGLRenderer`.
- Produces: `loadNatureAssets(renderer): Promise<NatureAssets>`, `disposeNatureAssets(assets): void`, and environment setup with a procedural fallback.

- [ ] Write failing tests for URL manifest completeness, optional-load fallback selection, and idempotent disposal helpers.
- [ ] Implement one shared loading manager and GLTF/HDR texture loaders using Three.js addons only.
- [ ] Make `createSky()` install the HDR environment/visible background when available and retain the current sky color on failure.
- [ ] Update `SceneManager` to load assets asynchronously, install them atomically, and ignore late completion after disposal.
- [ ] Run focused tests and the production build.
- [ ] Commit as `feat: load optimized nature assets and HDR lighting`.

### Task 5: PBR Terrain and Water

**Files:**
- Modify: `frontend/src/scene/Terrain.ts`
- Modify: `frontend/src/scene/Water.ts`
- Modify: `frontend/src/scene/SceneManager.ts`

**Interfaces:**
- Consumes: `NatureAssets` textures and existing terrain height function.
- Produces: PBR terrain with height/slope variation and animated environment-lit water while preserving existing `TerrainResult.heightAt`.

- [ ] Add tests for unchanged canonical `heightAt()` samples and deterministic slope/color classification.
- [ ] Add UVs, vertex colors, tiled albedo/normal/roughness maps, anisotropy cap, and correct texture color spaces to terrain.
- [ ] Add lightweight scrolling normal maps and environment response to water without reflection render passes.
- [ ] Extend `update(deltaSeconds)` and disposal contracts only where animation or textures require them.
- [ ] Run frontend tests and build.
- [ ] Commit as `feat: add PBR terrain and natural water`.

### Task 6: Real Vegetation, Instanced Distance Levels, and Quality Presets

**Files:**
- Rewrite: `frontend/src/scene/Vegetation.ts`
- Modify: `frontend/src/scene/SceneManager.ts`
- Modify: `frontend/src/components/ViewportCanvas.vue`

**Interfaces:**
- Consumes: `VegetationLayout`, `NatureAssets`, camera position, and existing `QualityPreset`.
- Produces: real broadleaf/conifer/grass/rock instance pools, `update(camera): void`, and complete disposal.

- [ ] Write focused tests for species-to-asset fallback mapping, distance-bucket boundaries, and quality density/distance values.
- [ ] Extract reusable geometry/materials from each optimized GLB and create instance pools by species and distance level.
- [ ] Populate pools from the layout, preserving deterministic transforms and using visibly different species silhouettes.
- [ ] Restrict shadow casters to near trees, disable grass shadows, and cull distant grass/rocks per quality preset.
- [ ] Replace window-only resize handling with `ResizeObserver` and test its cleanup through a small injectable resize callback.
- [ ] Run all frontend tests and build.
- [ ] Commit as `feat: render optimized mixed woodland vegetation`.

### Task 7: Performance Instrumentation and Browser Validation

**Files:**
- Create: `frontend/src/scene/PerformanceMonitor.ts`
- Create: `frontend/src/scene/PerformanceMonitor.test.ts`
- Modify: `frontend/src/scene/SceneManager.ts`
- Create: `docs/screenshots/phase05-overview.png`
- Create: `docs/screenshots/phase05-forest.png`
- Create: `docs/screenshots/phase05-ground-detail.png`
- Create: `docs/phase05-results.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: `WebGLRenderer.info`, RAF timestamps, viewport dimensions, and browser GPU renderer string.
- Produces: rolling FPS/frame-time metrics and a `?stats=1` overlay used for evidence, not normal UI.

- [ ] Write tests for warm-up exclusion, rolling FPS calculation, and empty-sample behavior.
- [ ] Implement a dependency-free monitor and optional overlay that reports FPS, frame time, draw calls, triangles, geometries, textures, viewport, and GPU string.
- [ ] Run the full backend suite, frontend suite, and production build.
- [ ] Start backend and frontend; verify connection, pause/resume, speeds, reconnect, resize, loading, and browser console.
- [ ] Capture the three Phase 0.5 views and retain `docs/screenshots/phase0-full-ui.png` as the before image.
- [ ] Measure a stable 1080p medium-quality camera view after warm-up on the actual browser GPU and record results honestly.
- [ ] Document assets/licenses, before/after differences, test output, measurements, and remaining limitations in `docs/phase05-results.md` and update README.
- [ ] Commit as `docs: verify Phase 0.5 visual realism`.

## Self-review

The plan covers every requested delivery: verified CC0 provenance, optimized deliverables, replaceable ecological layout, backend stability, frontend tests, real-browser validation, multiple captures, performance counters, explicit before/after comparison, and no Phase 1 work. Interfaces use one layout vocabulary throughout. The main unautomated risks—GPU selection, alpha overdraw, corrupt downloads, late async loads, and resource cleanup—are explicitly assigned to Tasks 3, 4, 6, and 7.
