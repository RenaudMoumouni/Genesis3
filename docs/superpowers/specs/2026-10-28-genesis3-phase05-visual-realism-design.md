# Genesis 3 Phase 0.5 Visual Realism Design

## Intent

Replace the Phase 0 placeholder landscape with a credible temperate mixed woodland while preserving the deterministic Python engine, WebSocket protocol v1, simulation controls, and headless operation. The result must be visibly different in a real browser, not merely structurally improved.

## Goals

- Use verifiable CC0 3D vegetation, rocks, PBR ground textures, and an HDR environment.
- Keep a 1080p medium-quality target of 60 FPS on an RTX A2000 4 GB.
- Isolate frontend procedural distribution behind data-only layout types that future Python biome/resource state can replace.
- Add focused frontend tests, browser validation, performance measurements, and before/after screenshots.
- Reject malformed `set_speed` commands without stopping the simulation thread.

## Non-goals

- No animals, resources, genetics, PyTorch, day/night cycle, weather, or Phase 1 biome simulation.
- No protocol version change and no backend-generated vegetation in Phase 0.5.
- No mirror water, screen-space ambient occlusion, depth of field, or heavy post-processing.
- No raw 4K/8K or multi-million-triangle source asset is shipped to the browser.

## Current Architecture

FastAPI owns `SimulationEngine` and broadcasts protocol-v1 world state at 20 Hz. Vue/Pinia owns connection and UI state. `SceneManager` owns the Three.js render loop and composes independent terrain, vegetation, sky, water, and camera factories. Phase 0.5 preserves these boundaries.

## Selected Approach

Use optimized Poly Haven CC0 assets with the existing Three.js runtime. Asset preparation is offline: source models are reduced to browser LODs, textures are resized to 1K or 2K, and deliverables are GLB plus compressed browser textures. Runtime rendering uses shared geometry/materials, `InstancedMesh`, distance buckets, capped pixel ratio, and restricted shadow casters.

The rejected procedural-only approach would add shader code without meeting the requested silhouette quality. Shipping high-resolution source assets was rejected because it would consume excessive download, VRAM, fill rate, and shadow time on a 4 GB GPU.

## Scene Design

### Environment and Lighting

Use a 1K outdoor HDRI for image-based lighting and a matching visible sky. Keep one directional light for shadows and a low-intensity hemisphere fill. Use ACES tone mapping, sRGB output, calibrated exposure, exponential fog, and a shadow camera focused on the playable terrain instead of adding post-processing.

### Terrain

Retain the exact Phase 0 height function and `heightAt()` contract. Add `slopeAt(x, z)` for ecological placement. Use a tiled grass/leaf PBR set with normal and roughness maps, vertex color variation from height, slope, and low-frequency moisture noise, plus real rock instances on steeper or sparse areas. Avoid a custom terrain shader in this phase unless the standard material cannot produce a meaningful visual improvement.

### Ecological Layout Boundary

`VegetationLayout.ts` defines data-only `VegetationInstance`, `VegetationLayout`, and `TerrainSampler` types. `createProceduralVegetationLayout(sampler, seed)` produces deterministic tree, grass-clump, and rock transforms without importing Three.js. `Vegetation.ts` consumes a layout and optimized render assets. Future Python biome data can replace the producer while keeping the renderer unchanged.

Placement uses deterministic clustered sampling, species weights, water exclusion, slope limits, minimum tree spacing, scale variation, and random rotation. It does not claim to simulate ecology; it is a replaceable visual distribution.

### Vegetation Rendering

Use at least two materially different tree silhouettes: one broadleaf and one conifer/sapling, plus real grass clumps and mossy rocks. Extract shared meshes/materials from optimized GLBs and render instance pools by species and distance level. Near trees cast shadows; distant vegetation and grass do not. Far vegetation uses reduced geometry or is culled rather than creating one `THREE.LOD` object per plant.

### Water

Keep the existing water level and plane. Add two scrolling normal-map layers, environment reflections, opacity, and restrained color. Do not render a second reflected scene.

## Assets and Licensing

All shipped art assets come from Poly Haven under CC0. Record canonical URL, asset author, source filename, transformation, output filename, and license in `frontend/public/assets/ASSET_LICENSES.md`.

- Jacaranda Tree: broadleaf source, reduced LOD only.
- Fir Sapling Medium: conifer source, reduced LOD only.
- Grass Medium 01: grass clump source, reduced and instanced.
- Rock Moss Set 01: rock variations.
- Leafy Grass and Forest Ground 04: PBR terrain sources.
- Kloofendal 48d Partly Cloudy (Pure Sky): 1K environment.

## Dependencies

No new runtime library. Use loaders included with `three`. Asset preparation
pins `@gltf-transform/cli` 4.5.1 as a one-off MIT-licensed command rather than a
permanent project dependency; Vitest is the MIT-licensed frontend test runner.

## Quality and Performance

Quality presets control pixel-ratio cap, shadow-map size, shadow distance, vegetation distance, and grass density. Medium is the acceptance profile. Measure FPS over a stable camera view after warm-up, and record renderer draw calls, triangles, texture/geometry counts, viewport size, and reported GPU. Indicative budgets are under 150 draw calls, under 1.5 million visible triangles, and comfortably below 4 GB VRAM; visual stability and measured frame rate take priority over any isolated counter.

## Loading, Failure, and Cleanup

The scene starts with terrain and a loading state, then installs assets atomically. A failed optional asset leaves a documented procedural fallback instead of a blank viewport. Every loaded texture, geometry, material, PMREM target, observer, animation frame, and DOM performance overlay is disposed on unmount.

## Validation

- Backend tests, including missing/non-finite `set_speed` cases.
- Vitest coverage for deterministic layout, water/slope exclusion, spacing, and fallback selection.
- TypeScript/Vite production build.
- Real-browser checks for WebSocket controls, reconnect behavior, resize, loading, console/WebGL errors, and cleanup.
- Screenshots: Phase 0 reference, Phase 0.5 overview, forest-level view, and ground/vegetation close-up.
- A written comparison and measured FPS/draw-call/triangle report.

## Risks

Alpha foliage can become fill-rate bound; use alpha test, distance limits, and few overlapping layers. Multi-material GLBs can multiply draw calls; merge compatible meshes during optimization. Shadow rendering can dominate GPU time; only near trees cast. Asset scale or color space can be wrong; validate each optimized GLB in-browser. Browser automation may not use the target GPU; record the actual renderer string and label non-A2000 results honestly.
