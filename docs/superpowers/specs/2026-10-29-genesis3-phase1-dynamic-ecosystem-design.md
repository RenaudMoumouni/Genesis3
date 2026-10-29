# Genesis 3 Phase 1 Dynamic Ecosystem Design

## Intent

Phase 1 turns the Phase 0.5 landscape into a deterministic, observable
ecosystem. Python remains the sole authority for simulated time, weather,
soil, vegetation biomass, and resources. Vue and Three.js consume that state
and render it; they never advance or randomize ecological state.

Success means the same seed, configuration, commands, and tick count produce
the same serialized world in threaded and headless execution. A day lasts 20
real minutes at 1x, existing speed controls scale execution cadence, and the
current terrain, water, controls, saves, and WebSocket clients remain usable.

Creatures, learning, hydrating, grazing, nutrient cycling, fire, erosion, and
complex succession are explicitly outside Phase 1.

## Existing Constraints

- The terrain and canonical water dataset cover exactly 200 x 200 metres,
  from `x=-100..100` and `z=-100..100`, with the origin at the centre, `x`
  east, `y` up, and `z` south.
- `WorldState.tick()` is the authoritative deterministic advancement point.
- `SimulationEngine` owns pause, speed, threading, and command ordering.
- The server broadcasts `world_state` at up to 20 Hz and `modules` is already
  an extensible JSON object in both protocol implementations.
- The frontend currently owns a seeded visual vegetation layout. Phase 1 may
  reuse those instances, but Python will own all ecological values that affect
  their condition or resource availability.

## Considered Architectures

1. A uniform ecological grid is simple and efficient but can create visibly
   square resources and has no stable higher-level resource identity.
2. Polygonal ecological zones are compact but make local moisture, growth,
   and future creature queries unnecessarily difficult.
3. The selected hybrid uses an authoritative NumPy grid for continuous state
   and later derives stable resource patches from it. Patches are projections,
   not independent mutable state.

The grid is implemented and validated first. Patch derivation is a later,
separately validated Phase 1 step.

## System Architecture

`WorldState` owns typed simulation modules rather than placing mutable NumPy
objects directly in its current public dictionary:

- `SimulationClock`: tick count and fixed simulated-time conversion;
- `WeatherSystem`: global atmospheric state for the 200 m world;
- `EcologyGrid`: static geography plus soil and vegetation fields;
- `ResourcePatchIndex`: a derived read model added only after grid validation;
- `EcosystemStats`: summaries derived from authoritative module state.

Each module has `tick`, `to_dict`, and `from_dict` responsibilities. Module
updates are invoked in a fixed order from `WorldState.tick()`:

1. advance the clock;
2. update weather when its cadence is due;
3. update soil when its cadence is due;
4. update vegetation when its cadence is due;
5. rebuild derived statistics and, later, dirty resource patches.

Systems receive only explicit inputs. Module-specific RNG streams are derived
deterministically from the world seed and stable module names. They serialize
their own generator state. Adding a random draw to weather must not change
vegetation initialization or any other subsystem.

Every rate equation receives its elapsed simulated seconds explicitly and
converts rates from its documented unit before integration. Module schedulers
consume fixed internal substeps, so calling a module frequently or batching
the same elapsed duration cannot silently change its result.

## Time Model and Cadences

The configured defaults are:

- engine tick rate: 20 ticks per real second at 1x;
- real seconds per simulated day: 1,200;
- simulated seconds per tick: 3.6;
- ticks per simulated day: 24,000.

Tick count is authoritative. Simulated seconds per tick are stored as the
exact rational ratio `86,400 / (tick_rate * real_seconds_per_day)` using the
Python standard library, avoiding accumulated floating-point drift. The wire
format exposes derived seconds as a number, but day boundaries and subsystem
due checks use integer ticks. Configuration values are positive integers and
serialized with the save.

Speed changes only the wall-clock interval between fixed ticks:

| Speed | Tick cadence | Real duration per simulated day |
| ---: | ---: | ---: |
| 0.5x | 10 ticks/s | 40 minutes |
| 1x | 20 ticks/s | 20 minutes |
| 2x | 40 ticks/s | 10 minutes |
| 5x | 100 ticks/s | 4 minutes |

Changing speed never changes the numerical step. Pause executes no ticks.
Headless execution calls the same `WorldState.tick()` path for a requested
tick or day count without sleeping or starting the engine thread.

Initial subsystem cadences are integer tick intervals:

| Process | Cadence | Simulated interval |
| --- | ---: | ---: |
| Clock and solar phase | 1 tick | 3.6 s |
| Weather integration | 20 ticks | 72 s |
| Weather regime decision | 500 ticks | 30 min |
| Soil water balance | 100 ticks | 6 min |
| Vegetation growth | 1,000 ticks | 1 h |
| Daily ecological summaries | 24,000 ticks | 1 day |

These are configuration values, but changing them is a simulation change and
therefore part of save metadata. Network and render cadences are deliberately
not simulation cadences.

## Spatial Geography

The ecological grid uses 40 columns by 40 rows of 5 m cells. Cell centres are
`x=-97.5..97.5` and `z=-97.5..97.5`. Storage is row-major by increasing `z`,
then increasing `x`; the flat index is `row * 40 + column`. Bounds and axes are
loaded from `shared/world/water-bodies.json`, not duplicated as literals in
the simulation.

Static fields are computed once and serialized or reproducibly rebuilt:

- `water_fraction`: deterministic sub-cell coverage in `[0,1]`, measured at a
  fixed 5 x 5 pattern of sub-cell centres;
- `is_submerged`: true when the cell centre lies in a canonical contour;
- `water_body_index`: canonical body index, or `-1`;
- `signed_water_distance_m`: negative in water, positive on dry land;
- `shore_influence`: smooth `[0,1]` value based on the matching body's outer
  shore width;
- `biome_id`: aquatic, riparian, meadow, or woodland;
- `base_fertility`: deterministic potential fertility in `[0,1]`.

Point-in-polygon, distance, bounds, and non-overlap rules match the existing
TypeScript semantics and use the same JSON. Shared fixture coordinates test
both implementations. No second water dataset is introduced.

Cells with submerged centres are explicitly aquatic, permanently saturated,
carry no terrestrial biomass, and retain their water body identity. The
coverage fraction supports statistics and boundary weighting but does not
override the centre-point classification. Dry cells receive a progressive
capillary moisture contribution through `shore_influence`; there is no binary
wet/dry step at the bank.

Phase 1 does not require Python to reproduce the frontend's full terrain
height function. Elevation and slope remain visual placement inputs until a
future feature requires authoritative navigation or runoff. This avoids two
independently implemented terrain algorithms.

## Authoritative Data Model

All dynamic grid fields are NumPy arrays with fixed shape `(40, 40)`:

- `soil_moisture`: normalized available water `[0,1]`;
- `fertility`: normalized growth potential `[0,1]`;
- `biomass_kg_m2`: dry plant biomass, non-negative;
- `plant_condition`: derived normalized health `[0,1]`;
- `resource_kg`: derived generic harvestable plant matter per cell,
  non-negative.

`fertility` is authoritative but changes only if an explicit future nutrient
rule is added. In initial Phase 1 it is initialized deterministically and
serialized unchanged. `plant_condition` and `resource_kg` are recomputed from
authoritative moisture, fertility, biomass, and biome parameters; they are not
independently mutated.

Generic plant matter is the only consumable resource taxonomy in Phase 1.
Grass, foliage, fruit, and seeds are deferred until creature requirements are
defined; no speculative resource fields are added now.

Global weather state contains:

- air temperature in degrees Celsius;
- relative humidity, cloud cover, and storm intensity in `[0,1]`;
- precipitation rate in millimetres per hour;
- wind speed in metres per second and direction in radians;
- current regime and time remaining in that regime;
- monotonically increasing revision and lightning event identifiers.

State dictionaries include a module schema version, configuration, arrays,
cadence counters, and RNG states. Loading validates shapes, finite values,
ranges, geography version, and configuration compatibility before replacing
the live state.

## Weather Rules

Weather is global over the small world and evolves through deterministic,
seeded target regimes: clear, cloudy, rain, and storm. Regime transitions are
evaluated every 30 simulated minutes. Time-of-day baselines alter target
temperature, but transitions use only the weather RNG stream.

The next regime is selected from weighted seeded probabilities rather than a
fixed order. Each episode receives a seeded duration sampled from a
regime-specific range and randomized target values within bounded ranges.
No four-state sequence is hard-coded.

Every weather step eases temperature, humidity, cloud cover, precipitation,
and wind toward the current regime's targets. Bounded noise is autocorrelated,
not sampled as unrelated values each step. Temperature combines a configurable
climate baseline, a smooth diurnal curve whose minimum precedes sunrise and
maximum occurs in the afternoon, and a weather anomaly. Phase 1 uses a fixed
12-hour photoperiod; latitude and annual seasons are deferred. Rain requires adequate
cloud and humidity. Storms are uncommon, bounded-duration regimes; lightning
events are deterministic event IDs and simulated timestamps.

The first implementation favors stable, inspectable equations over physical
atmospheric completeness. Every value is clamped to its documented range.

## Soil and Vegetation Rules

At each soil step, terrestrial cell moisture changes through:

`rain infiltration + shore recharge - evapotranspiration - drainage`.

Infiltration depends on precipitation and current saturation. Shore recharge
is continuous with `shore_influence`. Evapotranspiration increases with
temperature, wind, solar light, and biomass, and decreases with humidity and
cloud. Drainage removes only moisture above field capacity. Aquatic cells stay
saturated. Rates are expressed per simulated hour and multiplied by the fixed
soil-step duration.

At each vegetation step, each terrestrial cell applies bounded logistic
growth:

`growth = potential_rate * temperature_factor * moisture_factor * light_factor
* fertility * biomass * (1 - biomass / carrying_capacity)`.

Biomass loses mass through maintenance and stress when temperature or moisture
is unfavorable. Biome controls carrying capacity and response curves. Values
never become negative or exceed a documented safety cap. Aquatic cells keep
terrestrial biomass and resources at zero.

Biomes are stable Phase 1 classifications derived from canonical water
geography, shore influence, base fertility, and deterministic spatial
variation. Biomass changes within them; biome succession is deferred.

## Resource Patches

Patches are added only after grid dynamics pass deterministic and geographic
validation. A patch is a cached grouping of adjacent cells meeting resource
and biome thresholds. Its stable ID is derived from resource type and the
lowest member cell index. Patch area, centroid, total resource, and condition
are recomputed from grid cells.

No patch owns moisture, fertility, biomass, or consumable quantity. Future
consumption will modify authoritative cells and then invalidate affected
patches. If threshold changes split or merge a patch, deterministic IDs follow
the same minimum-index rule.

Likewise, frontend vegetation positions are only a deterministic candidate
pool for rendering. Grid biome and biomass values select how many candidates
are visible in each cell and determine their condition. The candidate pool may
be regenerated densely enough per cell during the ecology visual step; its
seed and positions have no ecological meaning and are never sent to Python.

## WebSocket v1 Contract

Phase 1 makes an additive extension under `WorldStateMsg.modules.ecosystem`.
Static geography and dynamic ecological fields have separate monotonic
revisions and separate snapshot sections:

```json
{
  "schema": 1,
  "revision": 42,
  "weather": { "temperatureC": 18.4, "cloudCover": 0.6 },
  "summary": { "meanSoilMoisture": 0.54, "totalBiomassKg": 8120.0 },
  "spatial": {
    "staticRevision": 1,
    "width": 40,
    "height": 40,
    "cellSizeM": 5,
    "minX": -100,
    "minZ": -100,
    "static": { "revision": 1, "biomeId": [], "waterFraction": [] },
    "dynamic": { "revision": 42, "soilMoisture": [], "biomassKgM2": [] }
  }
}
```

Exact field casing follows existing TypeScript wire conventions when the
implementation plan is written. The message type, commands, and protocol
number remain v1.

Compatibility is safe because the current client checks only
`type === 'world_state'`, stores `modules` as `Record<string, unknown>`, and
does not reject unknown nested values. The new frontend must also accept old
v1 messages with no `ecosystem` member. Backend and frontend tests cover both
directions before v1 is retained.

Clock messages gain only optional descriptive configuration fields; existing
`time`, `tick_count`, `seed`, and `tick_rate` meanings remain usable. `time`
continues to mean simulated seconds, now advancing 3.6 seconds per tick.

Weather and compact summary data may accompany regular world messages. Full
static and dynamic 1,600-cell snapshots are sent on initial connection. Later
dynamic snapshots are wall-clock throttled to no greater than 1 Hz and sent
only after their monotonic revision changes. Reconnection clears the frontend
revision gate and always receives a coherent static plus dynamic pair. Network
throttling and coalescing never affect simulation state.

The first implementation uses only infrequent flat JSON snapshots because the
payload is small and transparent. A later measured optimization may introduce
differential updates, but deltas are not part of the initial Phase 1 network
contract. Binary framing and compression dependencies are deferred.

The frontend keeps the last spatial snapshot when a later world message has no
`spatial` member. It replaces weather and summary by revision and never merges
individual grid values without matching revision metadata.

## Frontend Representation

A typed ecosystem adapter parses optional v1 module data and exposes readonly
weather, summaries, and spatial revisions. It validates dimensions and finite
values before publishing them. `SceneManager` receives explicit visual state;
it does not import Pinia or invent ecological values.

Visual responsibilities are:

- day/night: server time drives solar angle; light direction, color, fill,
  exposure, fog, and environment intensity transition smoothly;
- clouds: a low-cost procedural cloud layer changes opacity and motion from
  authoritative cloud cover and wind;
- precipitation: camera-local particles visualize the reported rate;
- wind: vegetation animation uses the reported vector but does not change
  instance positions or simulation state;
- storms: deterministic lightning event IDs trigger brief visual flashes once;
- soil: a 40 x 40 data texture supplies moisture/biome tinting without
  rebuilding the 215k-triangle terrain;
- vegetation: existing deterministic instances sample their grid cell and
  update scale, tint, and visibility only when ecological revisions change.

Visual interpolation between received states is allowed for smoothness. It
must freeze while paused and converge to server values; it is not persisted or
sent back. The existing low, medium, and high quality presets set particle,
cloud, and vegetation animation budgets.

## Statistics and Observability

The ecosystem summary exposes at least:

- simulated day and day fraction;
- weather regime and current atmospheric values;
- mean/minimum/maximum terrestrial soil moisture;
- total and mean biomass;
- aquatic, riparian, meadow, and woodland cell counts;
- stressed-cell and resource-rich-cell counts;
- ecosystem revision and last update tick.

These values appear in the Phase 1 side panel and are available in headless
serialized output. They are derived summaries, not separate state.

## Validation Strategy

Backend tests cover:

- exactly 24,000 ticks per default day and speed-to-wall-cadence behavior;
- equal state for threaded/manual/headless runs at the same tick count;
- deterministic same-seed results and meaningful different-seed variation;
- independent RNG streams and restore continuity;
- pause, resume, speed commands, and fixed numerical step;
- full save/load round trips at every subsystem cadence boundary;
- grid dimensions, centres, indexing, bounds, and water fixture parity;
- explicit aquatic cells, gradual shore influence, and no terrestrial aquatic
  biomass;
- finite bounded weather and ecology over long headless runs;
- 30-day and 90-day headless scenarios with finite bounded state, varied
  non-cyclic weather episodes, and exact replay from the same seed;
- equivalent results when the same simulated duration reaches a module through
  different external call batch sizes;
- rainfall increasing water storage, drought reducing it, and favorable
  conditions increasing biomass;
- resource and summary values exactly matching authoritative cells;
- patch determinism and grid derivation when patches are introduced;
- old/new v1 message compatibility and malformed module rejection.

Frontend tests cover optional ecosystem parsing, old v1 messages, revision
ordering, static/dynamic snapshot retention, reconnect reset behavior,
grid-to-world indexing, visual parameter mapping, pause behavior, and resource
cleanup. Production build remains mandatory.

Browser validation records day, night, clear, rain, and storm views; verifies
pause and all speed controls; checks that wet/dry vegetation changes are
visible without popping; and repeats the Phase 0.5 medium RTX A2000 performance
measurement.

## Delivery Sequence

1. **Time foundation:** configurable rational clock, 3.6-second step,
   serialization, speed tests, and unlimited headless runner.
2. **Python geography:** canonical JSON loader, 40 x 40 grid, aquatic mask,
   signed distance, shore influence, and cross-language fixtures.
3. **Weather core:** deterministic regimes, multiple cadences, serialization,
   long headless tests, and textual statistics only.
4. **Soil and biomass grid:** water balance, growth/stress, summaries, save/load,
   conservation and scenario tests. Validate the grid before proceeding.
5. **Network baseline:** optional typed `modules.ecosystem`, initial/periodic
   snapshots, coalescing, and v1 compatibility tests. Measure payloads before
   deciding whether deltas are worthwhile.
6. **Weather visuals:** day/night lighting, clouds, wind, rain, storms, and
   browser validation with existing quality presets.
7. **Ecology visuals:** moisture data texture and revision-driven vegetation
   condition, with visual and RTX A2000 performance checks.
8. **Derived patches:** stable resource grouping, statistics, spatial queries,
   and determinism tests; no creature behavior.
9. **Phase closure:** full automated suite, long headless run, save/restore,
   screenshots, protocol documentation, payload and performance report.

Each step is independently testable and must leave the previous Phase 0.5
features working. No later step begins merely because code compiles.

## Risks and Mitigations

- **5x overload:** 100 fixed ticks/s may exceed wall time after systems grow.
  Profile each step; vectorize grid updates and keep slow systems scheduled.
- **Save compatibility:** typed modules change serialized world content. Keep
  schema versions, validate before replacement, and test legacy empty modules.
- **Cross-language geography drift:** share the JSON and fixture coordinates;
  do not maintain a second contour file.
- **Numerical instability:** use fixed cadences, rate-per-hour equations,
  clamps, finite checks, and long headless tests.
- **Network churn:** coalesce revisions, cap spatial delivery at 1 Hz, and add
  deltas only after payload measurement.
- **Patch contradiction:** make patches disposable derived indexes with no
  independently mutable ecological quantities.
- **Visual performance:** use one small data texture and preset-bounded effects;
  avoid per-frame terrain or full-instance rebuilds.
- **Night rendering quality:** keep the HDR environment for image-based
  lighting but vary its intensity behind a procedural visual sky, avoiding
  expensive environment regeneration.

## Builder Decisions Still Allowed

The implementation plan may choose exact class/file names, weather coefficient
values, biome carrying capacities, color curves, and test fixture coordinates,
provided it preserves the units, cadences, authority boundaries, wire
compatibility, and staged delivery defined above.
