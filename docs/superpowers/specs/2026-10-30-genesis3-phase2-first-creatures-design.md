# GENESIS 3 — Phase 2 First Creatures Design

## Intent

Phase 2 introduces ten deterministic, autonomous small herbivores visually similar to roe deer. Python remains the only simulation authority. Three.js renders complete backend state and interpolates poses; it never chooses goals, changes physiology, or consumes resources.

Success means that individual animals visibly explore, navigate to food and canonical shorelines, eat, drink, rest, survive favorable conditions, and die under prolonged deprivation. Their food intake must reduce the existing authoritative biomass. The system must remain understandable, headless, saveable, deterministic, and compatible with WebSocket protocol v1.

## Goals and non-goals

Goals:

- One species and an initial population of ten stable individuals.
- Continuous metric positions over deterministic grid-based navigation.
- Explicit separation of perception, decision, navigation, physiology, ecological interaction, networking, and rendering.
- Exact save/restore and deterministic replay.
- Lightweight browser rendering with recognizable animated quadrupeds.
- Daily headless metrics, including exclusive behavior-time proportions.

Non-goals:

- Reproduction, age-related mortality, genetics, learning, neural networks, predators, social behavior, collision avoidance, flocking, NavMesh, or a generic ECS.
- Authoritative terrain height or slope in Python. Phase 2 navigation is authoritative in the horizontal X/Z plane; Three.js derives visual Y from the existing terrain function.
- Water depletion, carcass decomposition, or a generic inventory system.

## Existing integration points

- `WorldState.tick()` already defines deterministic system order.
- `SimulationConfig.simulated_seconds_per_tick` is the fixed elapsed simulated time used by every rate.
- `GridGeography` provides the 40 × 40 grid, metric bounds, cell lookup, water fractions, signed water distance, shore influence, and biome IDs.
- `WaterDataset` provides the canonical polygon contours used by both Python and Three.js.
- `EcologyGrid.biomass_kg_m2` is the plant source of truth. `resource_kg` is derived from biomass and biome; it must never become an independent food store.
- `WorldState.to_dict()/from_dict()` and the existing module schemas provide save boundaries.
- `WorldStateMsg.modules` and the frontend simulation store accept additive modules. Existing clients ignore unknown modules.
- `SceneManager`, `AssetLoader`, `Terrain.heightAt()`, and the quality presets provide the rendering boundary.

`ResourcePatchIndex` remains a summary index. Creature navigation must not target patch centroids because a centroid can be outside the accessible land belonging to its patch.

## Chosen architecture

The approved architecture is an authoritative `CreatureSystem` with an interchangeable controller.

```text
SimulationClock
  -> EcosystemSystem.advance()
  -> CreatureSystem.advance()
       -> PerceptionService observes read-only world state
       -> RuleBasedController returns an Intent
       -> GridNavigator validates and follows a route
       -> Physiology updates reserves and health
       -> EcologyInteraction resolves food requests
  -> snapshots and statistics
```

The controller returns intentions but cannot mutate the world. `CreatureSystem` validates and applies every intention. A future neural controller can implement the same narrow `decide(observation, rng) -> intent` contract without replacing navigation, physiology, resource accounting, saving, or networking.

Alternatives rejected:

- A monolithic FSM was smaller initially but would couple biological decisions to actuation and make later controller replacement invasive.
- A generic ECS or behavior framework would add abstractions without helping the initial ten creatures.

## Backend boundaries

The conceptual modules are:

- `creatures/state.py`: enums and serializable creature state.
- `creatures/perception.py`: immutable observations built from geography and ecology.
- `creatures/controller.py`: controller protocol and deterministic rule controller.
- `creatures/navigation.py`: route planning, shoreline targets, and continuous collision checks.
- `creatures/physiology.py`: elapsed-time-based reserve and health rules.
- `creatures/system.py`: ownership, tick orchestration, interactions, revisions, snapshots, and statistics.

This is a boundary design, not a requirement to create one class per trivial operation. Files may be combined when implementation remains clearer.

## Authoritative creature state

Each saved creature contains:

- stable `id`, such as `herbivore-0001`, and `species_id`;
- continuous finite `x_m`, `z_m`, heading, and current speed;
- behavior state: `idle`, `explore`, `seek_food`, `eat`, `seek_water`, `drink`, `rest`, or `dead`;
- energy, hydration, stamina, and health, each bounded to `[0, 1]`;
- current target kind and target metric position or grid cell;
- planned cell path and next waypoint index;
- decision accumulator and state-entry tick;
- alive flag, death tick, and death cause;
- cumulative consumed food and exclusive time counters per behavior category.

Hunger is derived as `1 - energy`; thirst is derived as `1 - hydration`. They are not saved separately.

`CreatureSystem` saves schema version, revisions, dedicated RNG state, initial population configuration, and the ordered creature list. Creature IDs are iterated in stable lexical order. A Phase 1 save without `modules.creatures` remains loadable and deterministically spawns the initial population at the restored tick; it cannot reconstruct creatures that did not exist historically.

The creature RNG uses a fixed integer derivation from the world seed and is independent of the weather/ecology RNG, so enabling Phase 2 does not change Phase 1 weather sequences.

## Tick order and cadences

Each world tick performs:

1. clock advance;
2. ecosystem advance;
3. creature perception/decision when due;
4. continuous movement and physiology using the exact simulated elapsed time;
5. grouped ecological interactions;
6. ecosystem-statistics refresh if consumption changed biomass.

Movement and physiology run every tick. Decisions run every 100 ticks, equivalent to six simulated minutes, and immediately when a target is reached, depleted, or invalidated. No equation depends on render frequency or wall-clock time.

The headless runner continues to execute the same tick path without sleeping or creating frontend state.

## Perception and rule controller

An observation contains only what the controller needs:

- the creature's reserves, state, position, and current target status;
- accessible food cells and their current resource quantities;
- canonical shoreline access candidates;
- local walkability and the current weather temperature;
- elapsed simulated time.

The initial food perception radius is 35 m. Candidates are ordered deterministically by distance and flat cell index. If no food is perceived, exploration chooses a reachable deterministic destination using the creature RNG. Water locations are static geography and may be queried globally by the rule controller; this avoids adding spatial memory merely to rediscover canonical lakes.

Controller priority with hysteresis:

1. remain `dead` when health is zero;
2. drink when at a bank and hydration is below 0.85;
3. eat when at food and energy is below 0.80;
4. seek water when hydration falls below 0.35;
5. seek food when energy falls below 0.40;
6. rest when stamina falls below 0.25 until it reaches 0.75;
7. otherwise explore, with short deterministic idle intervals between destinations.

Target invalidation forces an immediate new decision. The hysteresis prevents oscillation at thresholds. Tests and daily telemetry must flag an individual remaining in a non-resting, non-dead state without progress for more than a configurable diagnostic duration; this is an assertion/metric, not another behavior system.

## Navigation

### Grid route, continuous motion

A* runs on the existing 5 m ecological grid. Nodes are cell centers, but creature positions and waypoints remain continuous metric coordinates. The animal advances toward the next waypoint by `speed_m_s × elapsed_sim_seconds`, consuming any remaining distance across successive waypoints without overshoot.

The open-set ordering is `(f_cost, h_cost, flat_cell_index)`. Neighbor order is fixed. Eight-direction movement is allowed, but diagonals cannot cut between blocked orthogonal neighbors. The initial walking speed is 0.025 m/s of simulated time; it is calibrated with physiology rather than wall-clock animation.

### Partial-water cells

`water_fraction > 0` is not an automatic obstacle. It adds route cost and informs candidate selection. A node is usable when its continuous center/entry point is dry and the actual incoming segment is valid against the canonical water contours.

Every proposed movement sweep is checked in continuous X/Z space:

- the endpoint must remain inside terrain bounds;
- the segment must not enter or intersect a water polygon;
- a 0.35 m body-clearance margin is enforced using signed distance to the nearest contour;
- an invalid sweep stops at the last valid point, invalidates the route, and triggers replanning.

This contour check is authoritative. The grid is a planner, not the final collision oracle.

### Reliable shoreline access

Bank-access points are deterministically derived from the canonical polygon edges, sampled at regular metric intervals. Each point is offset outward by a 0.75 m drinking distance, verified outside the polygon, inside terrain bounds, and connected to a valid dry grid node by a contour-safe segment.

A thirsty animal routes to the nearest reachable bank-access point, not into an aquatic cell. `drink` is allowed only within the drinking tolerance of a validated bank point. The three water bodies therefore use the same canonical data as terrain, ecology, and creature navigation.

No NavMesh, slope avoidance, or dynamic obstacle avoidance is introduced. Several animals may visually overlap; deterministic small offsets around food and bank targets reduce exact stacking.

## Physiology

The model intentionally has four saved reserves:

- energy: metabolic/nutritional reserve;
- hydration: water reserve;
- stamina: short-term activity capacity, making rest distinct from eating;
- health: long-term survival state.

Initial calibration values per simulated hour:

| Effect | Proposed rate |
|---|---:|
| Basal energy cost | `-0.010` |
| Additional moving energy cost | `-0.006` |
| Basal hydration cost | `-0.015` |
| Additional moving hydration cost | `-0.008` |
| Moving stamina cost | `-0.18` |
| Resting stamina recovery | `+0.35` |
| Eating rate | up to `0.40 kg` |
| Energy gained per kg eaten | `+0.12` |
| Drinking hydration recovery | `+0.60` |
| Health loss at zero energy | `-0.025` |
| Health loss at zero hydration | `-0.050` |
| Resting health recovery with reserves above 0.5 | `+0.010` |

All rates multiply explicit simulated hours. Health losses add when both critical reserves are empty. Values are starting hypotheses, not acceptance targets. Headless calibration must seek stable, interpretable behavior across several seeds, not force constant population or reserves.

## Ecological consumption

Food is never duplicated into creature or patch storage. Eat requests address an ecology cell and request kilograms for the current elapsed time.

For each tick:

1. gather requests by cell;
2. sort consumers by stable creature ID;
3. read the cell's authoritative `resource_kg` once;
4. fulfill all requests if sufficient, otherwise allocate the available amount proportionally to requests in stable order;
5. subtract one aggregate amount from biomass using the biome's harvestable fraction and 25 m² cell area;
6. recompute that cell's resource from its new biomass;
7. distribute actual intake back to creatures;
8. increment ecology revisions and refresh statistics once.

The allocation sum is clamped to available resource. Biomass and resource are clamped at zero. Tests require conservation within a defined floating-point tolerance, no overconsumption, and identical contention results after save/restore.

Natural regeneration remains entirely in the existing vegetation system.

## Behavioral telemetry and calibration

Each live creature assigns every elapsed second to exactly one exclusive category:

- exploration;
- directed travel (`seek_food` or `seek_water`);
- eating;
- drinking;
- resting;
- idle.

The categories sum to total alive time. Daily and run-wide summaries report population mean, minimum, and maximum proportions, deaths by cause, distance traveled, food consumed, successful drinks, failed plans, and stuck detections.

Calibration runs cover at least 7, 30, and 90 simulated days for seeds 1, 7, and 42. They verify survival under favorable conditions, death under controlled deprivation, non-zero useful behavior diversity, absence of excessive state switching, finite bounded physiology, and no long-lived stuck state. Biomass is allowed to rise or fall according to the coupled system.

## Save and restore

The complete creature state, path progress, target, accumulators, telemetry, revisions, and RNG state are serialized. Restore validation rejects:

- unknown schema versions;
- duplicate IDs;
- non-finite or out-of-bounds positions;
- invalid reserve ranges;
- aquatic living positions;
- invalid path cells or targets;
- statistics inconsistent with authoritative creature records.

Split-run tests compare the complete saved dictionaries, not approximate public snapshots.

## WebSocket v1 extension

The protocol change is additive: `modules.creatures`. Protocol version remains 1 because `WorldStateMsg.modules` is already open and existing clients ignore unknown modules.

The module has monotonic `revision`, `poseRevision`, and `statusRevision` values and optional sections:

- connection snapshot: species metadata, all poses, physiology, and summary;
- pose snapshot at at most 10 Hz: stable ID, X/Z, heading, speed, behavior, alive/death tick;
- status snapshot at at most 1 Hz: energy, hydration, stamina, health, hunger, thirst, and cumulative intake;
- summary at 1 Hz: population counts, deaths, consumption, and behavior proportions.

Snapshots are complete for their section. Deltas are deferred until measurements justify them. On reconnect, the store resets and receives a complete coherent module snapshot. A dead creature remains in the roster so the frontend can play and retain its death pose.

Compatibility tests feed creature-extended messages to the Phase 1 message path and verify unchanged clock, controls, ecosystem parsing, and pause/speed commands.

## Three.js representation

The frontend adds a creature protocol parser, Pinia store, and a `CreatureRenderer` owned by `SceneManager`. The renderer maintains previous/current pose snapshots and interpolates X/Z and shortest-arc heading with a small snapshot delay. Y is always derived from `Terrain.heightAt(x, z)`. Pause freezes interpolation and animation time.

Animation mapping:

- `Walk`: explore and directed travel;
- `Eating`: eat;
- `Idle_Headlow` or `Idle`: drink;
- `Idle`/`Idle_2`: idle and rest;
- `Death`: play once and hold its final pose.

The model loader returns a species asset bundle, so replacing the deer requires changing asset metadata and animation mapping rather than simulation code.

Quality presets remain intact. Ten animals are rendered in all presets. Low disables creature shadows; Medium enables limited shadows; High enables all creature shadows. Animation mixers may update at a reduced visual rate only on Low, without changing interpolation or backend state.

## Deer asset inspection

Candidate inspected on 2026-10-30 from the official [Quaternius Ultimate Animated Animal Pack](https://quaternius.com/packs/ultimateanimatedanimals.html):

- official pack page: 12 animated models, glTF available, CC0, personal and commercial use;
- bundled `License.txt`: CC0 1.0 Universal / Public Domain Dedication;
- source file: `Deer.gltf`, SHA-256 `B8AFD0647E7A74332CE802C8326DFEFE1A2B76DA67AB925A631AADDB5AE9BDD4`;
- license file SHA-256: `83D8959F9FC56353ED571FBE2DC52E4BCD64508E2399501CD45AC2CE3DF0BF8C`;
- glTF 2.0 generated by Khronos Blender exporter 1.6.16;
- 2,098 triangles, 2,654 mesh vertices, one skin, seven skinned primitives, seven untextured materials;
- 13 clips: `Attack_Headbutt`, `Attack_Kick`, `Death`, `Eating`, `Gallop`, `Gallop_Jump`, `Idle`, `Idle_2`, `Idle_Headlow`, two hit reactions, `Jump_toIdle`, and `Walk`;
- native bounds approximately 1.46 m wide × 4.20 m high × 4.38 m long; proposed render scale `0.30`, giving about 1.26 m height;
- Y-up, root scale/rotation identity, and apparent forward direction +Z; orientation receives a browser visual smoke test before final conversion;
- the project's current Three.js `GLTFLoader` successfully parses all seven skinned meshes and all 13 clips.

The raw embedded glTF is 3.14 MiB and would cost seven draw calls per animal, about 20,980 triangles and 70 draw calls for ten animals. Before adoption, it is converted to GLB, unused attack/gallop/jump/hit clips are removed, and the seven flat-color materials are merged or atlased into one material when this preserves the appearance. The target is one skinned primitive per creature and no new runtime decoder dependency. The original source URL, hashes, download date, and CC0 text are documented alongside the optimized asset.

If material consolidation damages skinning or appearance, the verified seven-material asset remains acceptable for the first ten animals, subject to real Medium-preset measurement.

## Tests and acceptance

Backend unit and integration tests must demonstrate:

- deterministic spawn, perception, decisions, A*, tie-breaking, and continuous motion;
- partial-water cells are evaluated geometrically rather than blanket-blocked;
- every movement segment remains outside canonical polygons and terrain bounds;
- all three water bodies expose reachable drinking points;
- animals reach a bank and drink without entering water;
- animals find food and reduce authoritative biomass and total-biomass statistics;
- simultaneous consumption never exceeds available resource and is deterministic;
- favorable multi-day runs sustain animals without requiring constant reserves;
- controlled deprivation causes health loss and death;
- all physiological values remain finite and bounded;
- behavior proportions sum to one and show no permanent unintended state;
- exact save/restore at arbitrary movement, decision, and ecology cadence boundaries;
- identical 30/90-day runs for equal seeds and variability across different seeds;
- headless mode remains functional and measured;
- WebSocket v1 and legacy Phase 1 client behavior remain compatible.

Frontend tests must cover parser validation, monotonic snapshot handling, reconnection reset, interpolation, shortest heading rotation, animation mapping, pause behavior, dead-roster reconciliation, disposal, and quality settings.

Browser validation must show exploration, walking, eating, drinking at two different water bodies, resting, and death under a controlled scenario. It records FPS, frame time, draw calls, creature triangles, geometries, textures, and GPU for Low/Medium/High. RTX A2000 60 FPS at 1080p Medium is a hardware validation target, not a claim made by automated tests.

## Delivery sequence

The implementation plan should keep steps independently verifiable:

1. State, physiology, and deterministic controller contracts.
2. Polygon-safe navigation and shoreline access.
3. Ecological consumption and statistics.
4. `CreatureSystem`, saves, long-run calibration, and headless measurement.
5. Additive WebSocket snapshots and compatibility.
6. Verified/optimized deer asset, frontend store, interpolation, and animation.
7. Browser scenarios, preset measurements, final calibration, and documentation.

Each step requires focused tests and a coherent commit. Phase 2 remains unmerged until scientific, protocol, save, browser, and hardware validation are complete.

## Risks and explicit limits

- Five-metre A* routes can appear angular. Continuous waypoints and interpolation address this initially; NavMesh and generic path smoothing remain out of scope.
- Partial-water navigation is correct only if every movement sweep uses canonical contour tests; grid classification alone is insufficient.
- Backend navigation cannot account for visual slopes until terrain elevation becomes shared data.
- Accelerated simulation makes movement appear faster at 5×. Movement remains proportional to simulated time rather than being visually slowed by the frontend.
- Ten independent skinned animation mixers are appropriate now but must be measured before increasing population.
- There is no social spacing model. Small deterministic target offsets reduce exact overlap but do not simulate avoidance.
- Phase 1 saves can be loaded, but newly spawned Phase 2 animals begin at load time rather than receiving fictional historical state.
