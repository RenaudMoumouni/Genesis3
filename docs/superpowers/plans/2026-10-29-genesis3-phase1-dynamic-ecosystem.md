# Genesis 3 Phase 1 Dynamic Ecosystem Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a deterministic Python-owned weather, soil, vegetation, and resource simulation to the 200 x 200 m Phase 0.5 world, with efficient WebSocket snapshots and preset-aware Three.js representation.

**Architecture:** A fixed-step Python simulation owns a 40 x 40 NumPy ecology grid and global weather state. The existing WebSocket v1 contract gains an optional `modules.ecosystem` payload with separate static and dynamic revisions; Three.js renders snapshots without advancing ecology. Stable resource patches are derived only after the grid is validated.

**Tech Stack:** Python 3.12, NumPy, FastAPI, Pydantic, pytest, Vue 3, TypeScript, Pinia, Three.js, Vitest.

**Spec:** `docs/superpowers/specs/2026-10-29-genesis3-phase1-dynamic-ecosystem-design.md`

## Global Constraints

- Python is the only authority for weather, soil moisture, fertility, biomass, and resources.
- Keep WebSocket protocol number `1`; all Phase 1 fields are optional additive content under `modules.ecosystem`.
- Keep the fixed 20 Hz base tick and exact `18/5` simulated seconds per tick at the default 1,200-real-second day.
- Speed changes wall-clock tick cadence only: 0.5x, 1x, 2x, and 5x execute 10, 20, 40, and 100 fixed ticks per second.
- Equations consume explicit elapsed simulated time and module schedulers consume deterministic fixed substeps.
- Load water bounds, axes, contours, and shore widths from `shared/world/water-bodies.json`; do not create a second geography file.
- Start networking with full snapshots only. Do not implement spatial deltas without a separate measured decision.
- Preserve Low, Medium, and High rendering presets and the Phase 0.5 medium-profile performance baseline.
- Add no runtime dependency unless an existing standard-library, NumPy, Vue, or Three.js facility cannot perform the job.
- Do not implement creatures, consumption, learning, fire, erosion, nutrient cycling, or biome succession.

## Review Focus

- A save made exactly before or after a weather, soil, or vegetation cadence boundary must restore and continue bit-for-bit; Task 8 adds boundary parametrization.
- A server restart can lower revisions relative to browser memory; Task 10 resets revision gates at every WebSocket connection before accepting the initial pair.
- Invalid durations, array shapes, non-finite values, and mismatched geography versions must fail before replacing live state; Tasks 1, 7, and 8 add trust-boundary tests.
- A 5x engine must not silently drop fixed ticks when a slow ecology update occurs; Tasks 2 and 15 measure cadence and compare tick-count state rather than wall time alone.
- Paused rendering must freeze sun, clouds, rain, wind, and lightning without losing the latest server snapshot; Tasks 12 and 13 add paused-update tests.

---

## File Map

### Backend files to create

- `backend/genesis/simulation/config.py`: validated time and subsystem cadence configuration.
- `backend/genesis/modules/geography.py`: canonical water loader and 5 m static grid geography.
- `backend/genesis/modules/weather.py`: deterministic regimes and atmospheric state.
- `backend/genesis/modules/ecology.py`: soil, biomass, resources, summaries, and module orchestration.
- `backend/genesis/modules/patches.py`: derived stable plant-resource patches.
- `backend/genesis/protocol/ecosystem.py`: typed v1 ecosystem snapshot models.
- `tests/test_simulation_config.py`, `tests/test_geography.py`, `tests/test_weather.py`, `tests/test_ecology.py`, `tests/test_patches.py`, `tests/test_ecosystem_protocol.py`, `tests/test_ecosystem_long_run.py`: focused backend coverage.

### Backend files to modify

- `backend/genesis/simulation/clock.py`: rational simulated-time conversion and compatible serialization.
- `backend/genesis/simulation/world.py`: own and advance the ecosystem module.
- `backend/genesis/simulation/engine.py`: configured cadence, atomic network projection, and unlimited headless execution.
- `backend/genesis/protocol/messages.py`: retain v1 while typing optional ecosystem module output.
- `backend/genesis/main.py`: initial coherent snapshots and throttled dynamic snapshots.
- Existing backend tests: preserve legacy saves, commands, and WebSocket behavior.

### Frontend files to create

- `frontend/src/protocol/ecosystem.ts`: runtime validation and TypeScript ecosystem wire types.
- `frontend/src/stores/ecosystem.ts`: revision-aware static/dynamic snapshot cache.
- `frontend/src/scene/WeatherEffects.ts`: preset-bounded clouds, camera-local precipitation, wind, and lightning.
- `frontend/src/scene/EcologyTexture.ts`: 40 x 40 terrain ecology data texture.
- `frontend/src/components/EcosystemPanel.vue`: observable weather and ecology statistics.
- Matching `*.test.ts` files for each pure or resource-owning module.

### Frontend files to modify

- `frontend/src/protocol/messages.ts`: optional typed ecosystem module.
- `frontend/src/composables/useWebSocket.ts`: connection reset and snapshot dispatch.
- `frontend/src/stores/simulation.ts`: expose server clock and pause state needed by visuals.
- `frontend/src/components/ViewportCanvas.vue`: pass store state explicitly to `SceneManager`.
- `frontend/src/components/SidePanel.vue`: replace the Phase 1 placeholder.
- `frontend/src/scene/SceneManager.ts`: apply authoritative visual snapshots.
- `frontend/src/scene/Sky.ts`: day/night and weather-driven lighting.
- `frontend/src/scene/Terrain.ts`: sample the ecology texture without rebuilding geometry.
- `frontend/src/scene/Vegetation.ts` and `VegetationLayout.ts`: treat instances as grid-driven visual candidates.

---

### Task 1: Exact Simulation Time Configuration

**Files:**
- Create: `backend/genesis/simulation/config.py`
- Modify: `backend/genesis/simulation/clock.py`
- Create: `tests/test_simulation_config.py`
- Modify: `tests/test_clock.py`

**Interfaces:**
- Produces: `SimulationConfig(tick_rate: int = 20, real_seconds_per_day: int = 1200, weather_step_ticks: int = 20, weather_regime_ticks: int = 500, soil_step_ticks: int = 100, vegetation_step_ticks: int = 1000, world_data_path: Path | None = None)`.
- Produces: `SimulationConfig.simulated_seconds_per_tick: Fraction`, `ticks_per_day: int`, and `elapsed_seconds(ticks: int) -> Fraction`.
- Produces: `SimulationClock.tick(steps: int = 1)`, `time: float`, `day_index: int`, and `day_fraction: float` while preserving existing dictionary keys.

- [ ] **Step 1: Write failing configuration and clock tests**

  Assert defaults yield `Fraction(18, 5)`, 24,000 ticks/day, tick 24,000 equals 86,400 simulated seconds and day index 1, and invalid non-positive/non-integral configuration values raise `ValueError`. Assert the default world-data path resolves the canonical shared JSON from the repository root and an explicit path remains supported. Assert an old clock dictionary without new configuration fields still loads with defaults.

- [ ] **Step 2: Run the focused tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_simulation_config.py tests/test_clock.py -q`

- [ ] **Step 3: Implement the validated frozen configuration and rational clock**

  Keep tick count authoritative. Derive public float seconds from `Fraction` only at the serialization/UI boundary; do not repeatedly add `3.6` to a float.

- [ ] **Step 4: Run focused and existing clock/world tests**

  Run: `py -3.12 -m pytest tests/test_simulation_config.py tests/test_clock.py tests/test_world.py -q`
  Expected: all pass.

- [ ] **Step 5: Commit**

  `git commit -m "feat: add exact configurable simulation time"`

**Acceptance:** Default time is exact, configurable, backward-loadable, and independent of renderer or wall-clock sampling.

---

### Task 2: Fixed-Tick Engine and Unlimited Headless Runner

**Files:**
- Modify: `backend/genesis/simulation/engine.py`
- Modify: `backend/genesis/simulation/world.py`
- Modify: `tests/test_engine.py`
- Modify: `tests/test_world.py`

**Interfaces:**
- Consumes: `SimulationConfig` from Task 1.
- Produces: `SimulationEngine(seed: int, config: SimulationConfig | None = None)`.
- Produces: `SimulationEngine.run_headless(ticks: int) -> dict` and `WorldState.run_ticks(ticks: int) -> None`; both call the same `WorldState.tick()` path as the thread.

- [ ] **Step 1: Add failing fixed-step and headless tests**

  Assert 10, 20, 40, and 100 completed ticks represent the same per-tick `18/5` step regardless of selected speed. Assert `run_headless(24_000)` advances exactly one day without starting a thread or calling sleep. Assert negative tick counts fail and zero is a no-op.

- [ ] **Step 2: Run focused tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_engine.py tests/test_world.py -q`

- [ ] **Step 3: Add configuration plumbing and headless execution**

  Retain the existing engine interval formula `1 / (tick_rate * speed)`. Do not multiply ecological `dt` by speed. Keep command processing serialized through `enqueue()`.

- [ ] **Step 4: Add a no-dropped-ticks test with an injected stop condition**

  Test state equality after the same explicit tick count rather than asserting exact operating-system sleep timing.

- [ ] **Step 5: Run backend foundation tests**

  Run: `py -3.12 -m pytest tests/test_clock.py tests/test_world.py tests/test_engine.py -q`

- [ ] **Step 6: Commit**

  `git commit -m "feat: add fixed-step headless simulation runner"`

**Acceptance:** Threaded and headless paths advance identical fixed ticks; speed and pause retain their current public behavior.

---

### Task 3: Canonical Python Water Geography and 5 m Grid

**Files:**
- Create: `backend/genesis/modules/geography.py`
- Create: `tests/test_geography.py`
- Reference without modification: `shared/world/water-bodies.json`
- Reference for parity: `frontend/src/scene/WaterBodies.ts`

**Interfaces:**
- Produces: immutable `WaterBody`, `WaterDataset`, and `GridGeography` dataclasses.
- Produces: `load_water_dataset(path: Path) -> WaterDataset`, `point_in_polygon(x: float, z: float, contour) -> bool`, `signed_distance_to_contour(...) -> float`, and `build_grid_geography(dataset: WaterDataset, cell_size_m: float = 5.0) -> GridGeography`.
- `GridGeography` exposes `(40, 40)` arrays `water_fraction`, `is_submerged`, `water_body_index`, `signed_water_distance_m`, `shore_influence`, `biome_id`, and `base_fertility`, plus `flat_index(row, column)` and `cell_for(x, z)`.

- [ ] **Step 1: Add failing schema, bounds, and parity tests**

  Assert exact bounds `[-100,100]`, axes, 40 x 40 shape, centres `-97.5..97.5`, row-major indexing, all three stable water IDs, and shared inside/outside/edge fixture points matching TypeScript expectations.

- [ ] **Step 2: Add failing aquatic and shore tests**

  Assert submerged is determined by cell centre; `water_fraction` equals the fraction of the fixed 25 sub-cell samples inside a contour; aquatic cells have a body index; shore influence is 1 at/inside the contour, decreases smoothly on dry land, and reaches 0 at the configured outer shore width.

- [ ] **Step 3: Run the geography tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_geography.py -q`

- [ ] **Step 4: Implement the loader, geometry primitives, and grid construction**

  Resolve the canonical path from `SimulationConfig.world_data_path`, defaulting to repository-relative `shared/world/water-bodies.json`. Validate version, finite coordinates, winding, self-intersection, bounds, and non-overlap with the same trust-boundary behavior as the TypeScript loader.

- [ ] **Step 5: Run geography and existing frontend water tests**

  Run: `py -3.12 -m pytest tests/test_geography.py -q`
  Run: `cd frontend && npm.cmd test -- --run src/scene/WaterBodies.test.ts src/scene/Terrain.test.ts`

- [ ] **Step 6: Commit**

  `git commit -m "feat: add canonical Python ecology geography"`

**Acceptance:** Python and TypeScript agree on canonical water membership and shore distances without duplicating geography data.

---

### Task 4: Deterministic Non-Cyclic Weather

**Files:**
- Create: `backend/genesis/modules/weather.py`
- Create: `tests/test_weather.py`

**Interfaces:**
- Produces: `WeatherRegime(str, Enum)` with `clear`, `cloudy`, `rain`, `storm`.
- Produces: `WeatherState` with temperature, humidity, cloud cover, precipitation, wind, storm intensity, regime, episode remaining seconds, revision, and lightning event ID.
- Produces: `WeatherSystem(seed: int, config: SimulationConfig)`, `advance(elapsed_sim_seconds: Fraction, day_fraction: float) -> None`, `to_dict() -> dict`, and `from_dict(...) -> WeatherSystem`.

- [ ] **Step 1: Write failing determinism, duration, and bounds tests**

  Assert same seed and elapsed sequence produce exact dictionaries; different seeds diverge; every numeric value remains finite and in range; episode durations vary within regime-specific bounds; a fixed-seed 90-day sequence is not the repeated order clear/cloudy/rain/storm.

- [ ] **Step 2: Write the call-batching equivalence test**

  Advance one system using 20-tick elapsed chunks and another using larger chunks totaling the same simulated duration. Assert identical state and RNG state because `advance` consumes its own fixed 72-second substeps.

- [ ] **Step 3: Run tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_weather.py -q`

- [ ] **Step 4: Implement stable RNG derivation and regime selection**

  Derive the weather generator with `numpy.random.SeedSequence([world_seed, 0x57454154])`; never use Python's randomized `hash()`. Use weighted transitions, including self-renewal, rather than a fixed successor. Sample episode targets and these duration ranges: clear 2–12 h, cloudy 1–8 h, rain 0.5–6 h, storm 0.25–2 h.

- [ ] **Step 5: Implement explicit-time atmospheric integration**

  Convert all rates from per-hour units using `elapsed_sim_seconds / 3600`. Use exponential easing for target transitions so subdividing elapsed time does not alter relaxation. Keep stochastic draws at fixed internal boundaries only.

- [ ] **Step 6: Add round-trip and lightning event tests**

  Assert save/restore continues exactly and each lightning ID is emitted once in deterministic simulated time during storm conditions.

- [ ] **Step 7: Run focused tests and commit**

  Run: `py -3.12 -m pytest tests/test_weather.py -q`
  Commit: `git commit -m "feat: add deterministic dynamic weather"`

**Acceptance:** Weather is seeded and reproducible but neither fixed-duration nor cyclic; external call frequency cannot change a fixed-substep run.

---

### Task 5: Ecology Grid Initialization and Static Biomes

**Files:**
- Create: `backend/genesis/modules/ecology.py`
- Create: `tests/test_ecology.py`

**Interfaces:**
- Consumes: `GridGeography`, `SimulationConfig`, and `WeatherState`.
- Produces: `EcologyGrid.create(seed: int, geography: GridGeography) -> EcologyGrid`.
- `EcologyGrid` owns `(40,40)` float arrays `soil_moisture`, `fertility`, `biomass_kg_m2`, `plant_condition`, and `resource_kg`, and integer revisions `static_revision` and `dynamic_revision`.

- [ ] **Step 1: Write failing initialization tests**

  Assert exact shape and dtype, finite values, aquatic moisture 1, aquatic terrestrial biomass/resource 0, fertility and moisture in `[0,1]`, non-negative biomass/resource, and same-seed equality.

- [ ] **Step 2: Write failing biome tests**

  Assert aquatic cells are aquatic, dry shore-influenced cells are riparian, and remaining deterministic potential vegetation classifies meadow or woodland. Assert no runtime RNG order affects biome IDs.

- [ ] **Step 3: Run tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_ecology.py -q`

- [ ] **Step 4: Implement deterministic static and initial dynamic fields**

  Use coordinate hashing or a dedicated initialization RNG stream derived from `SeedSequence([seed, 0x45434F4C])`. Keep static classification independent from weather RNG draws.

- [ ] **Step 5: Run focused tests and commit**

  Run: `py -3.12 -m pytest tests/test_geography.py tests/test_ecology.py -q`
  Commit: `git commit -m "feat: initialize authoritative ecology grid"`

**Acceptance:** The full ecology state is Python-owned, bounded, deterministic, geographically coherent, and has no second resource state.

---

### Task 6: Explicit-Time Soil Water Balance

**Files:**
- Modify: `backend/genesis/modules/ecology.py`
- Modify: `tests/test_ecology.py`

**Interfaces:**
- Produces: `EcologyGrid.advance_soil(weather: WeatherState, solar_light: float, elapsed_sim_seconds: Fraction) -> None`.

- [ ] **Step 1: Add failing scenario tests**

  Assert rain increases mean dry-cell moisture, a hot/windy/dry scenario decreases it, shore-influenced cells remain wetter than otherwise identical distant cells, aquatic cells remain exactly 1, and all outputs remain finite in `[0,1]`.

- [ ] **Step 2: Add elapsed-time and batching tests**

  Assert zero elapsed time changes nothing. Assert the scheduler's fixed six-minute soil substeps produce identical results whether supplied one at a time or in a batched duration.

- [ ] **Step 3: Run focused tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_ecology.py -q`

- [ ] **Step 4: Implement vectorized infiltration, recharge, evapotranspiration, and drainage**

  Express every coefficient per simulated hour and multiply by `elapsed_sim_seconds / 3600`. Use an effective soil-water capacity of 150 mm, bounded infiltration, shore recharge toward saturation, weather/biomass evapotranspiration, and drainage only above field capacity.

- [ ] **Step 5: Run focused tests and commit**

  Run: `py -3.12 -m pytest tests/test_ecology.py -q`
  Commit: `git commit -m "feat: simulate soil moisture balance"`

**Acceptance:** Soil reacts in the expected direction to weather and water proximity while remaining bounded and cadence-safe.

---

### Task 7: Biomass, Generic Resources, and Statistics

**Files:**
- Modify: `backend/genesis/modules/ecology.py`
- Modify: `tests/test_ecology.py`

**Interfaces:**
- Produces: `EcologyGrid.advance_vegetation(weather: WeatherState, solar_light: float, elapsed_sim_seconds: Fraction) -> None`.
- Produces: immutable `EcosystemStats` and `EcologyGrid.statistics(day_index: int, last_tick: int) -> EcosystemStats`.

- [ ] **Step 1: Add failing favorable/stress tests**

  Assert favorable moisture, temperature, and light increase biomass below carrying capacity; drought or temperature stress decreases biomass; carrying capacity and zero lower bounds hold; aquatic biomass remains zero.

- [ ] **Step 2: Add resource derivation tests**

  Assert `resource_kg` is recomputed from biomass, 25 m² cell area, and biome harvestable fraction. Mutating biomass then recomputing must change resource exactly; no separate resource mutation API exists.

- [ ] **Step 3: Add statistics consistency tests**

  Assert cell counts total 1,600; total biomass equals the NumPy sum times cell area; mean/min/max moisture exclude aquatic cells; all summary values are finite and derived from current arrays.

- [ ] **Step 4: Run tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_ecology.py -q`

- [ ] **Step 5: Implement vectorized logistic growth and stress loss**

  Multiply documented hourly rates by elapsed simulated hours. Derive condition from the limiting temperature, moisture, light, and fertility factors. Increment `dynamic_revision` exactly once after each completed soil or vegetation substep that changes public dynamic fields.

- [ ] **Step 6: Run focused tests and commit**

  Run: `py -3.12 -m pytest tests/test_ecology.py -q`
  Commit: `git commit -m "feat: simulate biomass and plant resources"`

**Acceptance:** Biomass grows and degrades under testable conditions, and all resource/statistic values derive from authoritative cells.

---

### Task 8: World Integration, Scheduling, and Exact Save/Restore

**Files:**
- Modify: `backend/genesis/modules/ecology.py`
- Modify: `backend/genesis/simulation/world.py`
- Modify: `backend/genesis/simulation/engine.py`
- Modify: `tests/test_world.py`
- Modify: `tests/test_engine.py`
- Create: `tests/test_ecosystem_long_run.py`

**Interfaces:**
- Produces: `EcosystemSystem(seed: int, config: SimulationConfig, geography: GridGeography)` owning weather, grid, accumulators, and summaries.
- Produces: `EcosystemSystem.advance(elapsed_sim_seconds: Fraction, tick_count: int, day_fraction: float) -> None`, `to_dict()`, and `from_dict()`.
- Produces: `WorldState.ecosystem` and serialized `modules["ecosystem"]` while accepting legacy saves with no ecosystem module.

- [ ] **Step 1: Add failing fixed-order scheduling tests**

  Assert weather, soil, and vegetation revisions change only at 20-, 100-, and 1,000-tick boundaries and that weather inputs for a shared boundary are updated before soil and vegetation.

- [ ] **Step 2: Add cadence-boundary save tests**

  Parametrize ticks `19,20,99,100,999,1000,23999,24000`; serialize, restore, advance both worlds, and assert exact dictionaries including RNG and accumulators.

- [ ] **Step 3: Add trust-boundary tests**

  Reject wrong array shapes, NaN/Infinity, unsupported module schema, mismatched water dataset version, and invalid revision counters before assigning the loaded world. Verify a legacy empty `modules` save still loads and initializes Phase 1 state deterministically.

- [ ] **Step 4: Run integration tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_world.py tests/test_engine.py tests/test_ecosystem_long_run.py -q`

- [ ] **Step 5: Implement module scheduling and atomic serialization**

  Keep module accumulators in simulated-time units and consume fixed substeps in loops. `load_state` constructs and validates a replacement world before entering the engine lock and swapping it.

- [ ] **Step 6: Add 30-day and 90-day headless validation**

  Run fixed-seed scenarios and assert exact replay, no non-finite values, all documented bounds, more than one episode duration, at least three observed regimes for the fixture seed, soil response following rain, both positive and negative biomass changes, and exact mid-run save/restore continuation.

- [ ] **Step 7: Run all backend tests and record runtime**

  Run: `py -3.12 -m pytest tests/ -q`
  Acceptance target: the 90-day automated scenario completes in under 30 seconds on the development machine; optimize vectorization before weakening coverage.

- [ ] **Step 8: Commit**

  `git commit -m "feat: integrate deterministic ecosystem simulation"`

**Acceptance:** The same ticks produce the same complete world in live, manual, headless, and restored execution.

---

### Task 9: Additive v1 Snapshot Schema and Atomic Backend Projection

**Files:**
- Create: `backend/genesis/protocol/ecosystem.py`
- Modify: `backend/genesis/protocol/messages.py`
- Modify: `backend/genesis/simulation/engine.py`
- Create: `tests/test_ecosystem_protocol.py`
- Modify: `tests/test_protocol.py`

**Interfaces:**
- Produces Pydantic models `WeatherSnapshot`, `EcosystemSummarySnapshot`, `StaticSpatialSnapshot`, `DynamicSpatialSnapshot`, and `EcosystemModuleSnapshot`.
- Produces: `EcosystemSystem.to_public_snapshot(include_static: bool, include_dynamic: bool) -> dict`.
- Produces: `SimulationEngine.get_network_state(include_static: bool = False, include_dynamic: bool = False) -> dict`, serialized under one engine lock.

- [ ] **Step 1: Add failing legacy/new compatibility tests**

  Assert protocol remains `1`; old world messages without ecosystem parse; new messages with ecosystem parse; existing pause/resume/set-speed commands are byte-shape compatible; unknown ecosystem fields do not invalidate v1.

- [ ] **Step 2: Add static/dynamic snapshot tests**

  Assert static and dynamic revisions are monotonic non-negative integers, arrays flatten to exactly 1,600 finite values, dimensions and bounds match canonical geography, dynamic-only snapshots retain `staticRevision`, and an atomic snapshot's summary matches its arrays.

- [ ] **Step 3: Run protocol tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_protocol.py tests/test_ecosystem_protocol.py -q`

- [ ] **Step 4: Implement typed projection without changing command parsing**

  Keep `WorldStateMsg.modules` extensible for old clients. Do not expose RNG state, internal accumulators, or full save dictionaries over the network.

- [ ] **Step 5: Run protocol and engine tests**

  Run: `py -3.12 -m pytest tests/test_protocol.py tests/test_ecosystem_protocol.py tests/test_engine.py -q`

- [ ] **Step 6: Commit**

  `git commit -m "feat: add v1 ecosystem snapshot schema"`

**Acceptance:** v1 remains additive and backward-readable, with a clear static/dynamic boundary and coherent atomic snapshots.

---

### Task 10: Snapshot Broadcast and Reconnection Semantics

**Files:**
- Modify: `backend/genesis/main.py`
- Modify: `tests/test_app.py`
- Modify: `frontend/src/composables/useWebSocket.ts`
- Modify or create: `frontend/src/composables/useWebSocket.test.ts`

**Interfaces:**
- Backend initial WebSocket message includes static and dynamic snapshots.
- Regular messages always include compact weather/summary/revisions; dynamic spatial data is included at most once per wall second and only when `dynamic_revision` advances.
- Frontend connection open invokes `ecosystem.beginConnection()` before processing the initial snapshot.

- [ ] **Step 1: Add failing backend connection and throttle tests**

  With a controllable monotonic clock, assert initial connection gets a coherent static/dynamic pair, unchanged revisions send no spatial arrays, changed dynamic state is coalesced for one second, and simulation state is identical with or without broadcasts.

- [ ] **Step 2: Add failing frontend reconnect-dispatch test**

  Assert reconnect resets cached revision gates before a server restart's lower full revisions arrive; malformed messages remain ignored without closing the socket.

- [ ] **Step 3: Run tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_app.py -q`
  Run: `cd frontend && npm.cmd test -- --run src/composables/useWebSocket.test.ts`

- [ ] **Step 4: Implement snapshot selection and connection reset**

  Keep the existing 20 Hz maximum general broadcast. Use wall time only to throttle network output, never to advance or select simulation outcomes. Do not add deltas or a resync command.

- [ ] **Step 5: Run backend/frontend communication tests and commit**

  Run: `py -3.12 -m pytest tests/test_app.py tests/test_protocol.py tests/test_ecosystem_protocol.py -q`
  Run: `cd frontend && npm.cmd test -- --run`
  Commit: `git commit -m "feat: stream coherent ecosystem snapshots"`

**Acceptance:** Every connection can reconstruct current spatial state, and network frequency cannot affect simulation results.

---

### Task 11: Frontend Ecosystem Types and Revision-Aware Store

**Files:**
- Create: `frontend/src/protocol/ecosystem.ts`
- Create: `frontend/src/protocol/ecosystem.test.ts`
- Modify: `frontend/src/protocol/messages.ts`
- Create: `frontend/src/stores/ecosystem.ts`
- Create: `frontend/src/stores/ecosystem.test.ts`
- Modify: `frontend/src/composables/useWebSocket.ts`

**Interfaces:**
- Produces wire interfaces matching Task 9 and `parseEcosystemModule(value: unknown): EcosystemModuleSnapshot | null`.
- Produces Pinia actions `beginConnection()`, `applySnapshot(snapshot)`, and `reset()` plus computed `visualState` and monotonic cached revisions.

- [ ] **Step 1: Add failing parser trust-boundary tests**

  Accept a valid ecosystem module and an old v1 message without it. Reject wrong dimensions, array length not 1,600, NaN/Infinity, invalid ranges, and inconsistent static revision references.

- [ ] **Step 2: Add failing store ordering tests**

  Assert stale revisions are ignored within one connection, weather/summary can advance without spatial arrays, dynamic snapshots retain cached static data, and `beginConnection()` accepts lower coherent full revisions after restart.

- [ ] **Step 3: Run tests and confirm failure**

  Run: `cd frontend && npm.cmd test -- --run src/protocol/ecosystem.test.ts src/stores/ecosystem.test.ts`

- [ ] **Step 4: Implement parsing and the store without deep reactive arrays**

  Use shallow refs for flat immutable arrays; replace a complete snapshot by revision rather than mutating 1,600 reactive elements.

- [ ] **Step 5: Integrate dispatch and run frontend tests**

  Run: `cd frontend && npm.cmd test -- --run`

- [ ] **Step 6: Commit**

  `git commit -m "feat: cache authoritative ecosystem snapshots"`

**Acceptance:** The frontend tolerates old v1 messages, rejects corrupt spatial data, and recovers coherently after reconnect.

---

### Task 12: Day/Night and Weather-Driven Lighting

**Files:**
- Modify: `frontend/src/scene/Sky.ts`
- Modify: `frontend/src/scene/Sky.test.ts`
- Modify: `frontend/src/scene/SceneManager.ts`
- Modify: `frontend/src/scene/SceneManager.test.ts`
- Modify: `frontend/src/components/ViewportCanvas.vue`

**Interfaces:**
- Extends `SkyResult` with `applyWeather(state: WeatherVisualState): void`.
- Extends `SceneManager` with `applySimulationVisualState(state: EcosystemVisualState): void`.
- `WeatherVisualState` contains authoritative day fraction, temperature, cloud, precipitation, wind, storm/lightning, and paused values.

- [ ] **Step 1: Add failing pure visual-mapping tests**

  Assert midnight/noon/sunrise map to bounded sun angle, intensity, color, fill, fog, and exposure; cloud/storm darkening remains bounded; repeated same state is idempotent; paused state does not advance interpolation.

- [ ] **Step 2: Run tests and confirm failure**

  Run: `cd frontend && npm.cmd test -- --run src/scene/Sky.test.ts src/scene/SceneManager.test.ts`

- [ ] **Step 3: Implement explicit store-to-scene flow**

  `ViewportCanvas` watches revision/day/pause primitives and passes plain snapshots to `SceneManager`; scene files do not import Pinia. Keep the HDR texture as environment lighting and adjust intensity behind the visual sky rather than regenerating it.

- [ ] **Step 4: Run scene tests and build**

  Run: `cd frontend && npm.cmd test -- --run src/scene/Sky.test.ts src/scene/SceneManager.test.ts`
  Run: `cd frontend && npm.cmd run build`

- [ ] **Step 5: Commit**

  `git commit -m "feat: render authoritative day and weather lighting"`

**Acceptance:** Server time and weather visibly control lighting, while pause and existing rendering resources remain correct.

---

### Task 13: Preset-Bounded Local Weather Effects

**Files:**
- Create: `frontend/src/scene/WeatherEffects.ts`
- Create: `frontend/src/scene/WeatherEffects.test.ts`
- Modify: `frontend/src/scene/SceneManager.ts`
- Modify: `frontend/src/scene/Vegetation.ts`

**Interfaces:**
- Produces `createWeatherEffects(scene, camera, preset) -> { apply(state), update(deltaSeconds, paused), dispose() }`.
- Low/Medium/High precipitation budgets are 400/1,000/2,000 local particles; effects own no ecological state.

- [ ] **Step 1: Add failing lifecycle and preset tests**

  Assert preset particle caps, no particles at zero precipitation, effects follow camera position, pause freezes animation, lightning event IDs flash once, and all geometries/materials dispose.

- [ ] **Step 2: Run tests and confirm failure**

  Run: `cd frontend && npm.cmd test -- --run src/scene/WeatherEffects.test.ts`

- [ ] **Step 3: Implement low-cost visual effects**

  Use recycled camera-local points/line segments for rain, one low-resolution procedural cloud layer, shader displacement for visual wind, and a temporary light/exposure pulse for lightning. Do not add rigid bodies, collision, fluid simulation, or CPU raindrop integration across the world.

- [ ] **Step 4: Integrate with SceneManager and quality presets**

  Reuse the existing quality selection; do not add an Ultra preset or alter Phase 0.5 geometry budgets.

- [ ] **Step 5: Run frontend tests/build and commit**

  Run: `cd frontend && npm.cmd test -- --run`
  Run: `cd frontend && npm.cmd run build`
  Commit: `git commit -m "feat: add efficient local weather effects"`

**Acceptance:** Rain, clouds, wind, and lightning represent server state locally around the camera without frontend simulation physics.

---

### Task 14: Ecology Terrain Texture and Grid-Driven Vegetation

**Files:**
- Create: `frontend/src/scene/EcologyTexture.ts`
- Create: `frontend/src/scene/EcologyTexture.test.ts`
- Modify: `frontend/src/scene/Terrain.ts`
- Modify: `frontend/src/scene/Terrain.test.ts`
- Modify: `frontend/src/scene/Vegetation.ts`
- Modify: `frontend/src/scene/Vegetation.test.ts`
- Modify: `frontend/src/scene/VegetationLayout.ts`
- Modify: `frontend/src/scene/SceneManager.ts`

**Interfaces:**
- Produces `createEcologyTexture(width, height) -> { texture, apply(staticSnapshot, dynamicSnapshot), dispose }`.
- Extends `VegetationResult` with `applyEcology(staticSnapshot, dynamicSnapshot): void`.
- Produces pure `cellIndexAt(x, z, spatialMetadata) -> number | null` shared by terrain/vegetation tests.

- [ ] **Step 1: Add failing indexing and texture tests**

  Assert world corners/centres map to the correct row-major cells, out-of-bounds positions return null, texture dimensions remain 40 x 40, bytes map bounded moisture/biomass/biome values, and texture updates only on newer revisions.

- [ ] **Step 2: Add failing vegetation-authority tests**

  Assert aquatic candidates are hidden, meadow/woodland and biomass control candidate visibility/scale/condition, changing frontend seed cannot change server resource values, and all instance buffers remain within preset capacities.

- [ ] **Step 3: Run tests and confirm failure**

  Run: `cd frontend && npm.cmd test -- --run src/scene/EcologyTexture.test.ts src/scene/Terrain.test.ts src/scene/Vegetation.test.ts`

- [ ] **Step 4: Implement the small data texture and terrain sampling**

  Patch the existing terrain material once to sample the 40 x 40 texture for bounded dampness/biome tint. Do not rebuild terrain geometry or vertex colors per snapshot.

- [ ] **Step 5: Make existing instances a visual candidate pool**

  Keep asset models and deterministic positions, but let authoritative biome, biomass, and condition select visible counts, scale, and instance color. If coverage is insufficient, increase candidate density within existing preset budgets; never send candidates to Python.

- [ ] **Step 6: Run frontend tests/build and commit**

  Run: `cd frontend && npm.cmd test -- --run`
  Run: `cd frontend && npm.cmd run build`
  Commit: `git commit -m "feat: visualize authoritative ecology grid"`

**Acceptance:** Ecological changes are visible without creating a second frontend ecology or rebuilding the terrain each update.

---

### Task 15: Derived Stable Resource Patches

**Files:**
- Create: `backend/genesis/modules/patches.py`
- Create: `tests/test_patches.py`
- Modify: `backend/genesis/modules/ecology.py`
- Modify: `backend/genesis/protocol/ecosystem.py`
- Modify: `tests/test_ecosystem_protocol.py`

**Interfaces:**
- Produces immutable `ResourcePatch(id, cell_indices, centroid_x, centroid_z, area_m2, resource_kg, condition)`.
- Produces `ResourcePatchIndex.rebuild(grid: EcologyGrid) -> None`, `patch_at(x: float, z: float) -> ResourcePatch | None`, and `to_public_list() -> list[dict]`.

- [ ] **Step 1: Add failing derivation and stable-ID tests**

  Use four-neighbour connected components over resource-rich terrestrial cells. Assert patch ID is `plant:<minimum_flat_index>`, metrics equal member-cell sums, rebuild is deterministic, and no patch stores independently mutable resource.

- [ ] **Step 2: Add split/merge and query tests**

  Modify authoritative biomass around thresholds, rebuild, and assert deterministic split/merge IDs and correct `patch_at` boundary behavior.

- [ ] **Step 3: Run tests and confirm failure**

  Run: `py -3.12 -m pytest tests/test_patches.py -q`

- [ ] **Step 4: Implement derived patch indexing after grid validation**

  Rebuild only after vegetation revisions, or mark dirty and rebuild before a query/snapshot. Patches never participate in soil or growth equations.

- [ ] **Step 5: Expose compact patch summaries and test protocol output**

  Add patch list/revision to `modules.ecosystem.summary`; do not add creature actions or consumption commands.

- [ ] **Step 6: Run backend tests and commit**

  Run: `py -3.12 -m pytest tests/test_patches.py tests/test_ecology.py tests/test_ecosystem_protocol.py -q`
  Commit: `git commit -m "feat: derive stable plant resource patches"`

**Acceptance:** Patches provide stable spatial resource queries while every quantity remains derived from the grid.

---

### Task 16: Ecosystem UI, End-to-End Validation, and Phase Report

**Files:**
- Create: `frontend/src/components/EcosystemPanel.vue`
- Create: `frontend/src/components/ecosystemPresentation.ts`
- Create: `frontend/src/components/ecosystemPresentation.test.ts`
- Modify: `frontend/src/components/SidePanel.vue`
- Modify: `README.md`
- Create: `docs/phase1-results.md`
- Create screenshots under: `docs/screenshots/phase1/`

**Interfaces:**
- UI reads weather/summary computed state only; it sends no ecological mutation commands.

- [ ] **Step 1: Add failing presentation tests**

  Test pure presentation functions without adding a component-mount dependency. Assert loading/legacy state is safe and connected state formats simulated day, regime, temperature, rain, wind, mean soil moisture, biomass, stressed cells, and resource-rich cells with units. Browser validation covers the rendered component.

- [ ] **Step 2: Implement the panel and replace only the Phase 1 placeholder**

  Keep simulation controls, connection indicator, layout, and future Phase 2/experiments placeholders intact.

- [ ] **Step 3: Run complete automated verification**

  Run: `py -3.12 -m pytest tests/ -q`
  Expected: all backend tests, including 30/90-day headless scenarios, pass.

  Run: `cd frontend && npm.cmd test -- --run`
  Expected: all frontend tests pass.

  Run: `cd frontend && npm.cmd run build`
  Expected: type-check and production build pass; record bundle warning/size changes.

- [ ] **Step 4: Verify real browser scenarios**

  Capture representative day, night, rain, storm, wet-shore, dry/stressed vegetation, and restored-save views. Verify pause freezes ecology visuals, 0.5x/1x/2x/5x preserve fixed-step outcomes, reconnect restores coherent static/dynamic spatial state, and all three water bodies remain correct.

- [ ] **Step 5: Measure performance and payloads**

  On RTX A2000 at the established viewport, record FPS, draw calls, triangles, textures, and GPU for Low/Medium/High in clear and heavy-rain states. Record initial static+dynamic snapshot bytes, subsequent dynamic snapshot bytes, and delivery frequency. Do not add deltas unless a separately approved measurement shows snapshots are a material bottleneck.

- [ ] **Step 6: Document results, limitations, and protocol compatibility**

  Include exact test counts, headless 30/90-day runtimes, deterministic hashes, weather episode coverage, save/restore result, screenshots, GPU results, payload measurements, and remaining limitations. State explicitly that creatures were not started.

- [ ] **Step 7: Commit**

  `git commit -m "docs: validate Phase 1 dynamic ecosystem"`

**Acceptance:** Phase 1 is automated, headless, observable, visually validated, performant across presets, and backward-compatible with WebSocket v1.

---

## Implementation Gates

1. Tasks 1–4 must pass before ecology equations begin.
2. Tasks 5–8 validate the grid before any patch implementation.
3. Task 9 must prove v1 compatibility before frontend protocol work.
4. Tasks 10–11 must establish coherent reconnection before visual effects.
5. Tasks 12–14 must pass browser and preset checks before patches.
6. Task 15 adds only derived patches; it cannot introduce creature behavior.
7. Task 16 must verify the merged result, not only individual task branches.
