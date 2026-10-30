# GENESIS 3 Phase 2 First Creatures Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add ten deterministic, autonomous roe-deer-like herbivores that navigate, eat authoritative biomass, drink at canonical banks, rest, die, save exactly, synchronize through WebSocket v1, and render as animated quadrupeds.

**Architecture:** Python owns `CreatureSystem`, perception, controller decisions, polygon-safe grid navigation, physiology, resource consumption, mortality, saves, and snapshots. The frontend retains complete pose/status snapshots, interpolates X/Z and heading, derives Y from `Terrain.heightAt()`, and maps backend behaviors to Deer animations. The approved controller boundary remains `decide(observation, rng) -> intent`; no ECS, NavMesh, reproduction, genetics, or neural network is introduced.

**Tech Stack:** Python 3.12, dataclasses, `random.Random`, NumPy, FastAPI/Pydantic, pytest; Vue 3, TypeScript, Pinia, Three.js, Vitest; glTF Transform 4.5 as build-time asset tooling only.

**Spec:** `docs/superpowers/specs/2026-10-30-genesis3-phase2-first-creatures-design.md`

## Global Constraints

- Start execution from commit `c08b3f8` in a dedicated `feat/phase2-first-creatures` worktree; do not merge into `main` without explicit validation.
- Python is the only authority for position X/Z, decisions, physiology, consumption, and death; Three.js derives visual Y only.
- Every rate uses explicit elapsed simulated time; render frequency and wall-clock time cannot affect results.
- Use a dedicated serialized creature RNG derived from the world seed without consuming weather/ecology RNG state.
- Keep WebSocket protocol version 1; `modules.creatures` is additive and old clients must continue working.
- Initial population is exactly 10; stable IDs are `herbivore-0001` through `herbivore-0010`.
- Preserve the 40 × 40, 5 m ecology grid and all three canonical water polygons.
- Do not add an ECS, NavMesh, physics engine, reproduction, genetics, learning, predators, social behavior, or water depletion.
- Keep Low/Medium/High presets and avoid any new runtime asset decoder dependency.
- Use four-space Python indentation and two-space TypeScript indentation; expose and call `dispose()` for Three.js resources.
- After every task, run its focused tests, check invariants, review the diff, and make the listed coherent commit.

## Review Focus

- **Corrupt or legacy saves:** NaN, duplicate IDs, invalid paths, aquatic live positions, and missing Phase 2 modules must reject safely or migrate deterministically — pinned in Task 7.
- **Contour edge cases:** tangency, partial-water cells, diagonal corner cutting, and movement near every water body must never enter canonical polygons — pinned in Tasks 3 and 4.
- **Scarce shared food:** simultaneous requests must conserve resource, avoid negative biomass, and resolve identically independent of input ordering — pinned in Task 5.
- **Network disorder:** reconnects, omitted optional sections, duplicate/out-of-order revisions, pause, and dead records must not rewind or duplicate frontend state — pinned in Tasks 8 and 9.
- **Asset degradation/failure:** consolidation must retain required clips and skinning; missing assets or clips must fall back safely and all GPU resources must be disposed — pinned in Tasks 10 and 11.

## File Map

Backend additions:

- `backend/genesis/modules/creatures/state.py`: enums, state, species profile, serialization validation.
- `backend/genesis/modules/creatures/physiology.py`: elapsed-time reserve, recovery, and death equations.
- `backend/genesis/modules/creatures/perception.py`: immutable deterministic observations.
- `backend/genesis/modules/creatures/controller.py`: intent contract and rule controller.
- `backend/genesis/modules/creatures/navigation.py`: A*, contour sweeps, bank points, continuous route following.
- `backend/genesis/modules/creatures/interactions.py`: deterministic grouped food allocation.
- `backend/genesis/modules/creatures/system.py`: population ownership, spawning, orchestration, telemetry, saves, snapshots.
- `backend/genesis/protocol/creatures.py`: Pydantic public snapshot schemas.

Frontend additions:

- `frontend/src/protocol/creatures.ts`: wire types and defensive parser.
- `frontend/src/stores/creatures.ts`: monotonic snapshots, selection, connection reset.
- `frontend/src/scene/Creatures.ts`: clones, mixers, interpolation, animation mapping, quality, disposal.
- `frontend/src/components/CreaturesPanel.vue`: population summary and individual inspector.
- `frontend/src/components/creaturePresentation.ts`: testable UI formatting.
- `frontend/tools/optimize-deer.mjs` and `verify-deer.mjs`: reproducible offline asset processing and assertions.
- `frontend/public/assets/creatures/deer.glb`: optimized runtime model.
- `frontend/public/assets/creatures/LICENSE.md`: exact source, hashes, download date, and CC0 text.

Existing integration files change only where required: `simulation/config.py`, `simulation/world.py`, `simulation/engine.py`, `modules/ecology.py`, `main.py`, protocol exports, `useWebSocket.ts`, `ViewportCanvas.vue`, `SidePanel.vue`, `AssetLoader.ts`, `SceneManager.ts`, and their focused tests.

## Dependency Order

| Task | Depends on | Unlocks |
|---|---|---|
| 1. State and physiology | — | 2, 6, 7 |
| 2. Perception and controller | 1 | 6 |
| 3. A* and contour safety | — | 4, 6 |
| 4. Banks and continuous movement | 1, 3 | 6 |
| 5. Ecological consumption | — | 6 |
| 6. CreatureSystem and telemetry | 1–5 | 7, 8 |
| 7. World integration and saves | 6 | 8, 13 |
| 8. Backend WebSocket module | 7 | 9 |
| 9. Frontend protocol/store | 8 | 11, 12 |
| 10. Deer asset pipeline | — | 11 |
| 11. Three.js renderer | 9, 10 | 13 |
| 12. Individual inspector | 9 | 13 |
| 13. Long runs and browser validation | 7, 11, 12 | final review |

---

### Task 1: Authoritative State, Physiology, and Mortality

**Objective:** Define the smallest complete saved creature state and deterministic elapsed-time physiology without navigation or ecology integration.

**Files:**
- Create: `backend/genesis/modules/creatures/__init__.py`
- Create: `backend/genesis/modules/creatures/state.py`
- Create: `backend/genesis/modules/creatures/physiology.py`
- Create: `tests/test_creature_physiology.py`

**Interfaces:**
- Produces: `BehaviorState`, `DeathCause`, `CreatureState`, `PhysiologyRates`, `ROE_DEER_RATES`.
- Produces: `advance_physiology(creature: CreatureState, elapsed_sim_seconds: Fraction, food_kg: float = 0, drinking: bool = False) -> None`.
- Invariant: hunger and thirst are derived properties; all four saved reserves remain finite in `[0, 1]`.

- [ ] **Step 1: Write failing physiology tests**

Add tests named `test_physiology_uses_elapsed_simulated_time`, `test_eating_drinking_and_rest_restore_distinct_reserves`, `test_prolonged_deprivation_causes_death`, and `test_physiology_rejects_non_finite_or_negative_elapsed_time`. Assert one 3,600-second call equals ten 360-second calls within `1e-12`, rates match the spec, health reaches zero only after deprivation, and dead state is terminal.

- [ ] **Step 2: Run the red tests**

Run: `py -3.12 -m pytest tests/test_creature_physiology.py -v`

Expected: FAIL because the creature package does not exist.

- [ ] **Step 3: Implement state and physiology**

Use mutable dataclasses for simulation state and frozen dataclasses for rates. Implement the exact rates from the spec, additive critical health losses, resting recovery only with energy/hydration above 0.5, clamping after each update, and a stable death cause priority of dehydration before starvation.

- [ ] **Step 4: Verify focused invariants**

Run: `py -3.12 -m pytest tests/test_creature_physiology.py -v`

Expected: all tests PASS; no NaN, negative reserve, or spontaneous recovery from death.

- [ ] **Step 5: Commit**

```bash
git add backend/genesis/modules/creatures tests/test_creature_physiology.py
git commit -m "feat: add deterministic creature physiology"
```

**Acceptance:** Physiology is independent of call frequency, rest is distinct from eating, starvation/dehydration can kill, and no unrelated system changes.

---

### Task 2: Perception and Interchangeable Rule Controller

**Objective:** Produce immutable observations and deterministic intentions while preventing the controller from mutating world state.

**Files:**
- Create: `backend/genesis/modules/creatures/perception.py`
- Create: `backend/genesis/modules/creatures/controller.py`
- Create: `tests/test_creature_controller.py`

**Interfaces:**
- Consumes: `CreatureState`, `BehaviorState`, `EcologyGrid`, `GridGeography`.
- Produces: frozen `FoodCandidate`, `CreatureObservation`, `IntentKind`, `CreatureIntent`.
- Produces: `CreatureController` protocol with `decide(observation: CreatureObservation, rng: random.Random) -> CreatureIntent`.
- Produces: `build_observation(creature, ecosystem, bank_points) -> CreatureObservation` and `RuleBasedController`.

- [ ] **Step 1: Write failing perception/controller tests**

Cover 35 m food visibility, stable `(distance, flat_index)` ordering, read-only observations, hydration priority, energy priority, stamina/rest hysteresis, deterministic exploration for equal RNG state, terminal death, and immediate target invalidation.

- [ ] **Step 2: Confirm RED**

Run: `py -3.12 -m pytest tests/test_creature_controller.py -v`

Expected: FAIL on missing observation/controller interfaces.

- [ ] **Step 3: Implement the narrow controller boundary**

Return intentions only: `idle`, `explore`, `seek_food`, `eat`, `seek_water`, `drink`, `rest`. Do not expose mutable NumPy arrays in observations. Use the approved thresholds 0.35/0.85 hydration, 0.40/0.80 energy, and 0.25/0.75 stamina.

- [ ] **Step 4: Verify focused tests and existing ecology tests**

Run: `py -3.12 -m pytest tests/test_creature_controller.py tests/test_ecology.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/genesis/modules/creatures tests/test_creature_controller.py
git commit -m "feat: add deterministic herbivore controller"
```

**Acceptance:** The controller is replaceable, deterministic, mutation-free, and does not oscillate at thresholds in focused sequences.

---

### Task 3: Deterministic A* and Canonical Contour Safety

**Objective:** Plan grid routes without treating every partially aquatic cell as blocked, while making canonical polygons the final movement authority.

**Files:**
- Create: `backend/genesis/modules/creatures/navigation.py`
- Create: `tests/test_creature_navigation.py`

**Interfaces:**
- Produces: `GridNavigator(geography: GridGeography, water: WaterDataset, clearance_m: float = 0.35)`.
- Produces: `plan(start: Point2, goal: Point2) -> tuple[int, ...] | None`, `cell_waypoint(flat_index: int) -> Point2`, and `segment_is_walkable(start: Point2, end: Point2) -> bool`.
- A* ordering: `(f_cost, h_cost, flat_cell_index)` with fixed neighbor order and no diagonal corner cutting.

- [ ] **Step 1: Write failing route and geometry tests**

Add exact tests for stable tie-breaking, out-of-bounds endpoints, tangent/entering/crossing segments, a partial-water cell whose dry segment is accepted, a partial-water segment that intersects water and is rejected, and forbidden diagonal corner cutting.

- [ ] **Step 2: Confirm RED**

Run: `py -3.12 -m pytest tests/test_creature_navigation.py -v`

Expected: FAIL because `GridNavigator` is missing.

- [ ] **Step 3: Implement A* and continuous sweep validation**

Use `water_fraction` as added route cost, never as a blanket veto. Validate endpoints, polygon intersection, and 0.35 m signed-distance clearance. Keep all heap tie-break fields numeric and stable.

- [ ] **Step 4: Verify navigation plus canonical geography**

Run: `py -3.12 -m pytest tests/test_creature_navigation.py tests/test_geography.py -v`

Expected: PASS for all three canonical polygons and existing geography invariants.

- [ ] **Step 5: Commit**

```bash
git add backend/genesis/modules/creatures/navigation.py tests/test_creature_navigation.py
git commit -m "feat: add polygon-safe creature navigation"
```

**Acceptance:** Equal inputs yield identical paths; no accepted segment enters water or leaves bounds; partial-water cells are judged geometrically.

---

### Task 4: Reachable Banks and Continuous Waypoint Motion

**Objective:** Derive reliable access around every canonical water body and move continuously without overshoot.

**Files:**
- Modify: `backend/genesis/modules/creatures/navigation.py`
- Modify: `tests/test_creature_navigation.py`

**Interfaces:**
- Produces: frozen `BankAccessPoint(water_body_id, x_m, z_m, cell_index)`.
- Produces: `build_bank_access_points(dataset, navigator, sample_interval_m: float = 5.0, offset_m: float = 0.75) -> tuple[BankAccessPoint, ...]`.
- Produces: `advance_route(creature: CreatureState, navigator: GridNavigator, distance_m: float) -> MovementResult`.

- [ ] **Step 1: Add failing tests for all three waters**

Parameterize `legacy-southwest-pond`, `central-valley-lake`, and `northeast-meadow-pond`. Assert each has at least one dry, in-bounds, reachable access point; route samples remain dry; motion consumes multiple short waypoints without overshoot; an invalidated segment stops and requests replanning.

- [ ] **Step 2: Confirm RED**

Run: `py -3.12 -m pytest tests/test_creature_navigation.py -k "bank or motion" -v`

Expected: FAIL on missing bank/motion APIs.

- [ ] **Step 3: Implement bank sampling and progressive motion**

Sample polygon edges in metric space, offset outward 0.75 m, validate against bounds/contours, and deduplicate by rounded coordinates. Move by `speed × elapsed`, update shortest heading, validate every sweep, and retain unused movement distance across waypoints.

- [ ] **Step 4: Verify every water body from multiple starts**

Run: `py -3.12 -m pytest tests/test_creature_navigation.py tests/test_geography.py -v`

Expected: PASS; no body lacks a bank target.

- [ ] **Step 5: Commit**

```bash
git add backend/genesis/modules/creatures/navigation.py tests/test_creature_navigation.py
git commit -m "feat: add continuous bank navigation"
```

**Acceptance:** Animals can stop within drinking tolerance at all three waters and never occupy an aquatic point.

---

### Task 5: Authoritative Food Consumption and Contention

**Objective:** Reduce biomass safely and allocate a scarce shared cell deterministically among simultaneous eaters.

**Files:**
- Modify: `backend/genesis/modules/ecology.py`
- Create: `backend/genesis/modules/creatures/interactions.py`
- Create: `tests/test_creature_consumption.py`
- Modify: `tests/test_ecology.py`

**Interfaces:**
- Produces: `EcologyGrid.consume_resource(flat_index: int, requested_kg: float) -> float`.
- Produces: `EcosystemSystem.refresh_statistics(tick_count: int) -> None`.
- Produces: frozen `FoodRequest(creature_id, cell_index, requested_kg)` and `allocate_food(requests, available_kg) -> dict[str, float]`.

- [ ] **Step 1: Write failing conservation/contention tests**

Assert invalid indices/non-finite requests reject; consumption never exceeds current resource; resource remains exactly derived from biomass; three same-cell requests receive deterministic proportional shares regardless of input ordering; allocation sums to available within `1e-12`; biomass and resource never become negative; total biomass statistics decrease by the consumed biomass mass.

- [ ] **Step 2: Confirm RED**

Run: `py -3.12 -m pytest tests/test_creature_consumption.py -v`

Expected: FAIL on missing consumption APIs.

- [ ] **Step 3: Implement allocation and single aggregate cell mutation**

Group requests before calling ecology, sort IDs, allocate proportionally when scarce, consume once per cell, and return actual shares. Increment ecology revisions and refresh statistics once after all changed cells.

- [ ] **Step 4: Verify resource invariants and regressions**

Run: `py -3.12 -m pytest tests/test_creature_consumption.py tests/test_ecology.py tests/test_patches.py -v`

Expected: PASS; patch rebuilding continues to use revised resources.

- [ ] **Step 5: Commit**

```bash
git add backend/genesis/modules/ecology.py backend/genesis/modules/creatures/interactions.py tests/test_creature_consumption.py tests/test_ecology.py
git commit -m "feat: consume authoritative plant resources"
```

**Acceptance:** Food contention is conservative, order-independent, deterministic, and immediately visible in ecosystem statistics.

---

### Task 6: CreatureSystem, Spawn, Behavior Accounting, and Orchestration

**Objective:** Assemble the approved components into a ten-animal simulation module with useful telemetry.

**Files:**
- Create: `backend/genesis/modules/creatures/system.py`
- Modify: `backend/genesis/simulation/config.py`
- Create: `tests/test_creature_system.py`
- Modify: `tests/test_simulation_config.py`

**Interfaces:**
- Produces: `CreatureSystem(seed, config, geography, water_dataset, controller=None)`.
- Produces: `advance(elapsed_sim_seconds: Fraction, tick_count: int, ecosystem: EcosystemSystem) -> None`.
- Produces: `CreatureStats`, `to_dict()`, `from_dict(...)`, and `to_public_snapshot(...)` stubs consumed by later protocol tasks.
- Adds config values `creature_population=10` and `creature_decision_ticks=100` with positive-integer validation.
- RNG derivation is exactly `seed ^ 0xC0FFEE`; spawn candidates are contour-safe terrestrial cells with `resource_kg >= 10`, sorted by flat index and sampled without replacement.

- [ ] **Step 1: Write failing system tests**

Cover stable IDs, deterministic dry/resource-capable spawn, independent RNG, decision cadence plus immediate invalidation, actual explore/seek/eat/drink/rest transitions, exclusive behavior counters summing to alive time, distance/intake counters, death records, and stuck detection without creating a new behavior.

- [ ] **Step 2: Confirm RED**

Run: `py -3.12 -m pytest tests/test_creature_system.py tests/test_simulation_config.py -v`

Expected: FAIL on missing system/config fields.

- [ ] **Step 3: Implement minimal orchestration**

Advance creatures in stable ID order, gather food requests before allocation, derive movement distance from 0.025 m/s and elapsed simulated time, update one exclusive telemetry bucket per tick, and bump pose/status/overall revisions only when their authoritative content changes. Count no-progress outside idle/rest/dead as stuck after 21,600 simulated seconds.

- [ ] **Step 4: Verify focused behavior sequences**

Run: `py -3.12 -m pytest tests/test_creature_system.py tests/test_creature_controller.py tests/test_creature_navigation.py tests/test_creature_consumption.py -v`

Expected: PASS; no creature remains unintentionally stuck in controlled favorable scenarios.

- [ ] **Step 5: Commit**

```bash
git add backend/genesis/modules/creatures/system.py backend/genesis/simulation/config.py tests/test_creature_system.py tests/test_simulation_config.py
git commit -m "feat: add authoritative creature system"
```

**Acceptance:** Ten animals execute the complete rule loop, telemetry is exhaustive, and no frontend/network code is needed to run it.

---

### Task 7: World Integration, Exact Saves, and Headless Runs

**Objective:** Insert creatures after ecology in every tick, preserve old saves, and restore arbitrary in-progress routes exactly.

**Files:**
- Modify: `backend/genesis/simulation/world.py`
- Modify: `backend/genesis/simulation/engine.py`
- Modify: `tests/test_world.py`
- Modify: `tests/test_engine.py`
- Create: `tests/test_creature_save_restore.py`

**Interfaces:**
- `WorldState.creatures` owns the system and is serialized as `modules.creatures` schema 1.
- Phase 1 saves lacking the module spawn the deterministic population at restored tick.
- `SimulationEngine.run_headless()` continues to use the normal world tick path.

- [ ] **Step 1: Write failing integration/save tests**

Test exact tick ordering, Phase 1 migration, split runs at movement/decision/ecology boundaries, RNG continuation, paused engine loading, and rejection of unknown schema, NaN/out-of-bounds/aquatic positions, duplicate IDs, invalid cells/paths, inconsistent stats, and malformed RNG state.

- [ ] **Step 2: Confirm RED**

Run: `py -3.12 -m pytest tests/test_creature_save_restore.py tests/test_world.py tests/test_engine.py -v`

Expected: FAIL because world state does not own creatures.

- [ ] **Step 3: Integrate lifecycle and strict restoration**

Construct creatures from the same geography/water dataset as ecology, call them after `ecosystem.advance`, serialize full internal state, and validate a replacement world completely before swapping it into the engine.

- [ ] **Step 4: Verify exactness and Phase 1 stability**

Run: `py -3.12 -m pytest tests/test_creature_save_restore.py tests/test_world.py tests/test_engine.py tests/test_ecosystem_long_run.py -v`

Expected: PASS; equal-seed split and uninterrupted dictionaries are identical.

- [ ] **Step 5: Commit**

```bash
git add backend/genesis/simulation tests/test_creature_save_restore.py tests/test_world.py tests/test_engine.py
git commit -m "feat: persist creatures in world state"
```

**Acceptance:** Saves are exact, corrupt input is rejected before mutation, Phase 1 saves load, and headless execution needs no renderer.

---

### Task 8: Additive WebSocket v1 Creature Snapshots

**Objective:** Expose reconnect-safe static, pose, physiology, and summary snapshots without sending physiology at 20 Hz.

**Files:**
- Create: `backend/genesis/protocol/creatures.py`
- Modify: `backend/genesis/protocol/__init__.py`
- Modify: `backend/genesis/simulation/engine.py`
- Modify: `backend/genesis/main.py`
- Create: `tests/test_creature_protocol.py`
- Modify: `tests/test_app.py`
- Modify: `tests/test_protocol.py`

**Interfaces:**
- Produces Pydantic schemas `CreatureModuleSnapshot`, `CreaturePoseSnapshot`, `CreatureStatusSnapshot`, `CreatureSummarySnapshot`, and `SpeciesSnapshot` using existing camel-case conventions.
- Extends `get_network_state(include_creature_static=False, include_creature_poses=False, include_creature_status=False)`.
- Adds a broadcast gate: poses at most 10 Hz, status/summary at most 1 Hz, complete initial snapshot on connection.

- [ ] **Step 1: Write failing schema, cadence, and compatibility tests**

Assert schema bounds, monotonic revisions, full reconnect snapshot, optional section omission, pose/status cadence under changing revisions, no physiology-only payload at 20 Hz, dead roster retention, pause behavior, and legacy parsing/control behavior with an unknown `creatures` module.

- [ ] **Step 2: Confirm RED**

Run: `py -3.12 -m pytest tests/test_creature_protocol.py tests/test_app.py tests/test_protocol.py -v`

Expected: FAIL on missing creature protocol.

- [ ] **Step 3: Implement additive module and independent gates**

Keep `PROTOCOL_VERSION = 1` and command actions unchanged. Reset gates during lifespan startup and include all creature sections for each newly connected client.

- [ ] **Step 4: Verify protocol and existing WebSocket tests**

Run: `py -3.12 -m pytest tests/test_creature_protocol.py tests/test_app.py tests/test_protocol.py tests/test_ecosystem_protocol.py -v`

Expected: PASS; ecosystem snapshot cadence remains unchanged.

- [ ] **Step 5: Commit**

```bash
git add backend/genesis/protocol backend/genesis/simulation/engine.py backend/genesis/main.py tests/test_creature_protocol.py tests/test_app.py tests/test_protocol.py
git commit -m "feat: stream creature snapshots over protocol v1"
```

**Acceptance:** Old clients remain functional, reconnect gets coherent complete state, poses are smooth-capable, and physiology is capped at 1 Hz.

---

### Task 9: Frontend Protocol and Monotonic Creature Store

**Objective:** Parse defensive optional snapshots and retain coherent previous/current pose frames for interpolation and inspection.

**Files:**
- Create: `frontend/src/protocol/creatures.ts`
- Create: `frontend/src/protocol/creatures.test.ts`
- Create: `frontend/src/stores/creatures.ts`
- Create: `frontend/src/stores/creatures.test.ts`
- Modify: `frontend/src/composables/useWebSocket.ts`

**Interfaces:**
- Produces: `parseCreatureModule(value: unknown): CreatureModuleSnapshot | null`.
- Store exposes `previousPoses`, `currentPoses`, `statusById`, `summary`, `species`, `selectedId`, `applySnapshot`, `beginConnection`, and `selectCreature`.

- [ ] **Step 1: Write failing parser/store tests**

Cover NaN/out-of-range values, duplicate IDs, unknown behavior, missing optional sections, duplicate revisions, out-of-order revisions, complete pose replacement, dead records, connection reset, selection removal, and an ecosystem-only legacy message.

- [ ] **Step 2: Confirm RED**

Run: `cd frontend && npm test -- --run src/protocol/creatures.test.ts src/stores/creatures.test.ts`

Expected: FAIL on missing modules.

- [ ] **Step 3: Implement parser, store, and WebSocket routing**

Ignore malformed creature modules without discarding valid clock/ecosystem state. Update each optional section only when its own revision is monotonic. Reset all creature snapshots before reconnect initialization.

- [ ] **Step 4: Verify frontend protocol/store regressions**

Run: `cd frontend && npm test -- --run src/protocol src/stores`

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/protocol frontend/src/stores frontend/src/composables/useWebSocket.ts
git commit -m "feat: receive monotonic creature snapshots"
```

**Acceptance:** Network disorder cannot rewind state, malformed creature data cannot break Phase 1 visuals, and reconnect starts from a clean generation.

---

### Task 10: Reproducible Deer Asset and License Pipeline

**Objective:** Produce a verified optimized GLB while preserving skinning and required clips, and record measurable before/after evidence.

**Files:**
- Modify: `frontend/package.json`
- Modify: `frontend/package-lock.json`
- Create: `frontend/tools/optimize-deer.mjs`
- Create: `frontend/tools/verify-deer.mjs`
- Create: `frontend/public/assets/creatures/deer.glb`
- Create: `frontend/public/assets/creatures/LICENSE.md`
- Modify: `frontend/public/assets/ASSET_LICENSES.md`
- Create: `docs/phase2-deer-asset-report.md`

**Interfaces:**
- Add build-time dev dependencies pinned to glTF Transform 4.5 packages; no runtime dependency or compressed decoder.
- Add `npm run asset:deer:optimize -- --input <source.gltf>` producing the fixed runtime path, and `npm run asset:deer:verify -- <path>` for source/output reports and assertions.
- `npm run asset:deer:verify` exits non-zero unless required clips `Death`, `Eating`, `Idle`, `Idle_2`, `Idle_Headlow`, and `Walk`, one skin, finite bounds, expected triangle ceiling, and valid materials are present.

- [ ] **Step 1: Add the verifier against the raw inspected source**

Assert source SHA-256 `B8AFD0647E7A74332CE802C8326DFEFE1A2B76DA67AB925A631AADDB5AE9BDD4`, 2,098 triangles, seven primitives/materials, and all 13 source clips. Record source/license URLs and CC0 hash `83D8959F9FC56353ED571FBE2DC52E4BCD64508E2399501CD45AC2CE3DF0BF8C`.

- [ ] **Step 2: Install only pinned build tooling**

Run: `cd frontend && npm install --save-dev @gltf-transform/core@4.5.0 @gltf-transform/extensions@4.5.0 @gltf-transform/functions@4.5.0`

Expected: lockfile changes only; production dependency tree remains unchanged.

- [ ] **Step 3: Implement and run the optimization pipeline**

Use palette material consolidation, primitive join, animation resampling, pruning, and GLB output. Remove unused attack/gallop/jump/hit clips. Do not add Draco or Meshopt. Run the verifier on source and output.

- [ ] **Step 4: Measure and document before/after structure**

Record bytes, triangles, vertices, primitives, materials, skins, clip names/durations, bounds, and expected ten-animal draw calls. If consolidation breaks skinning/clips or does not reduce draw calls, retain the verified seven-material model and document why.

- [ ] **Step 5: Verify loader compatibility**

Run: `cd frontend && npm run asset:deer:verify && npm run build`

Expected: GLTFLoader parses the asset; required animations and skin remain; TypeScript production build passes.

- [ ] **Step 6: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/tools frontend/public/assets/creatures frontend/public/assets/ASSET_LICENSES.md docs/phase2-deer-asset-report.md
git commit -m "assets: add optimized CC0 deer"
```

**Acceptance:** Provenance is auditable, required animations survive, output is replaceable through one asset URL, and consolidation has measured evidence rather than an assumed benefit.

---

### Task 11: Three.js Creature Renderer, Interpolation, and Presets

**Objective:** Render all backend creatures with correct altitude, orientation, animation, pause behavior, quality settings, fallback, and cleanup.

**Files:**
- Modify: `frontend/src/scene/AssetLoader.ts`
- Create: `frontend/src/scene/Creatures.ts`
- Create: `frontend/src/scene/Creatures.test.ts`
- Modify: `frontend/src/scene/SceneManager.ts`
- Modify: `frontend/src/scene/SceneManager.test.ts`
- Modify: `frontend/src/components/ViewportCanvas.vue`

**Interfaces:**
- Produces: `createCreatures(scene, terrainHeightAt, asset, quality): CreatureRenderer` with `applySnapshot`, `update`, and `dispose`.
- Produces pure `interpolatePose(previous, current, alpha)` and `clipNameForBehavior(behavior)` for Vitest.
- Add render category `creatures` and include it in stats overlay.

- [ ] **Step 1: Write failing renderer-helper tests**

Cover midpoint X/Z, shortest-arc heading across ±π, snapping on generation/ID changes, Y from `heightAt`, behavior-to-clip mapping, Death play-once/final hold, pause freeze, Low/Medium/High shadow rules, missing asset/clip fallback, dead/live reconciliation, and idempotent disposal.

- [ ] **Step 2: Confirm RED**

Run: `cd frontend && npm test -- --run src/scene/Creatures.test.ts src/scene/SceneManager.test.ts`

Expected: FAIL on missing renderer.

- [ ] **Step 3: Implement asset cloning and animation mapping**

Use `SkeletonUtils.clone` per individual and one `AnimationMixer` per clone. Scale by 0.30, apply the visually verified forward-axis correction once at the species root, interpolate with a 100 ms snapshot delay, and never extrapolate biological state.

- [ ] **Step 4: Integrate SceneManager and stats**

Feed snapshots from the creature store through `ViewportCanvas`; update positions/animations each render frame; disable shadows on Low, use limited shadows on Medium, and enable all on High. Keep the procedural recognizable quadruped fallback if the GLB fails.

- [ ] **Step 5: Verify tests and build**

Run: `cd frontend && npm test -- --run src/scene && npm run build`

Expected: PASS; no leaked mixers, geometries, materials, or animation handles.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/scene frontend/src/components/ViewportCanvas.vue
git commit -m "feat: render animated herbivores"
```

**Acceptance:** Creatures move and orient smoothly, animations reflect only backend behavior, presets remain distinct, and missing assets do not crash the scene.

---

### Task 12: Population Summary and Individual Inspection

**Objective:** Replace the Phase 2 placeholder with a compact selector and observable state for each creature.

**Files:**
- Create: `frontend/src/components/CreaturesPanel.vue`
- Create: `frontend/src/components/creaturePresentation.ts`
- Create: `frontend/src/components/creaturePresentation.test.ts`
- Modify: `frontend/src/components/SidePanel.vue`
- Modify: `frontend/src/stores/creatures.test.ts`

**Interfaces:**
- `creatureRows(selectedPose, selectedStatus)` returns label/value rows for state, health, energy/hunger, hydration/thirst, stamina, consumed food, position, and alive/death cause.
- Panel lists stable IDs and alive/dead state, writes `selectedId`, and retains selection across monotonic updates.

- [ ] **Step 1: Write failing presentation and selection tests**

Assert readable bounded percentages, state/death labels, stable ID ordering, safe empty state, explicit selection, retained dead selection, and selection reset only when the ID truly disappears or reconnect begins.

- [ ] **Step 2: Confirm RED**

Run: `cd frontend && npm test -- --run src/components/creaturePresentation.test.ts src/stores/creatures.test.ts`

Expected: FAIL on missing presentation API.

- [ ] **Step 3: Implement the minimal inspector**

Use a native `<select>` for the ten IDs and a definition list matching `EcosystemPanel`; do not add routing, modal infrastructure, or 3D raycasting. Remove the `future` style from the Creatures section only.

- [ ] **Step 4: Verify frontend tests and build**

Run: `cd frontend && npm test -- --run src/components src/stores && npm run build`

Expected: PASS; empty/disconnected states remain safe.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components frontend/src/stores/creatures.test.ts
git commit -m "feat: inspect individual creatures"
```

**Acceptance:** A user can inspect any living or dead animal without adding a second source of truth or a complex interaction system.

---

### Task 13: Long-Run Calibration, Browser Scenarios, and Final Validation

**Objective:** Calibrate only from evidence, demonstrate all behaviors visually, and close the phase with full regression/performance results.

**Files:**
- Create: `tests/test_creature_long_run.py`
- Modify only if diagnostics prove imbalance: `backend/genesis/modules/creatures/state.py` or `physiology.py`
- Create: `docs/phase2-results.md`
- Create: `docs/screenshots/phase2/*`

**Interfaces:**
- Add a test helper that returns daily population, reserve, intake, distance, mortality, stuck, ecology, and exclusive behavior metrics for a seed and day count.

- [ ] **Step 1: Add failing scientific/headless tests**

For seeds 1, 7, and 42, run 7-day focused survival plus deterministic 30-day comparisons; run one 90-day save-split exactness case. Assert finite bounds, same-seed exactness, different-seed variability, behavior proportions summing to one, useful non-zero exploration/travel/eating/drinking/rest, no unintended permanent state, no water crossing, and favorable survival. Add a controlled no-food/no-water case that ends in death.

- [ ] **Step 2: Run diagnostics before tuning**

Run: `py -3.12 -m pytest tests/test_creature_long_run.py -v -s`

Expected: tests expose actual survival and behavior distributions. Record them before changing coefficients.

- [ ] **Step 3: Calibrate only diagnosed parameters**

Change one documented rate/threshold group at a time, rerun seeds, and retain changes only when they remove a measured imbalance without forcing constant reserves or eliminating behavioral diversity.

- [ ] **Step 4: Run the full automated suite**

Run:

```bash
py -3.12 -m pytest tests/ -v
cd frontend
npm test -- --run
npm run build
npm run asset:deer:verify
```

Expected: all backend/frontend tests and production build PASS; warnings are documented.

- [ ] **Step 5: Validate in a real browser**

Capture panorama/population, close-up walk, eating, drinking at the main lake, drinking at a pond, rest, death in a controlled scenario, individual inspector, and raw-versus-consolidated Deer comparison from equivalent camera/light settings. Verify pause, 0.5×/1×/2×/5×, reconnect, day/night, rain, and all three quality presets.

- [ ] **Step 6: Record performance and headless measurements**

Record FPS, frame time, draw calls, total and creature triangles, geometries, textures, viewport, and GPU for Low/Medium/High; benchmark 1× tick work, 5× realtime engine behavior, and 30/90-day headless throughput. Do not claim RTX A2000 validation unless it is actually run there.

- [ ] **Step 7: Review whole-branch invariants**

Confirm no protocol version bump, no reproduction/genetics/neural code, canonical water file unchanged, Phase 1 long-run tests unchanged, user untracked files preserved, branch clean, and every creature/public revision monotonic.

- [ ] **Step 8: Commit final calibration and evidence**

```bash
git add tests/test_creature_long_run.py backend/genesis/modules/creatures docs/phase2-results.md docs/screenshots/phase2
git commit -m "test: validate Phase 2 creature ecology"
```

**Acceptance:** Automated and visual evidence demonstrates all required behaviors, exact restoration, ecological coupling, browser stability, and measured performance without beginning Phase 3 work.

## Final Review Gate

Before presenting Phase 2 for validation:

- Review every commit against the design and this plan.
- Run `git diff --check` and the full commands from Task 13 on the exact final tree.
- List commits, files changed, tests, long-run tables, resource effects, behavior proportions, asset/license details, screenshots, browser statistics, headless timing, and remaining limitations.
- Keep `feat/phase2-first-creatures` unmerged and unpushed until explicit authorization.
