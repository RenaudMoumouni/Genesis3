# Genesis V2 — V1 200 × 200 m characterization

Date: 2026-11-29

Branch: `feat/v2-world-expansion`

Source commit: `6cbc723d3d12517f979b49c4970ec0ba14c68e62`
World: 200 × 200 m, 40 × 40 cells, 5 m cells, seed 7 unless stated otherwise

## Scope and invariants

This report characterizes the restored V1 without changing simulation logic,
biological rules, cadences, protocol, or rendering code. The existing benchmark
scripts were reused. Extra measurements were performed through one-off process
instrumentation and `cProfile`; no long multi-day simulation was repeated.

The reported wall times are single-machine observations, not pass/fail targets.
Initialization samples use fresh Python processes. Warm initialization samples
reuse the process-level geography cache. Headless benchmarks ran without the
browser or local development servers.

## Measurement environment

### Hardware and operating system

| Item | Value |
|---|---|
| OS | Microsoft Windows 11 Professionnel, 10.0.26200, build 26200 |
| CPU | Intel Core i7-11800H @ 2.30 GHz |
| CPU topology | 8 cores / 16 logical processors |
| Physical RAM | 34,065,145,856 bytes (31.72 GiB) |
| Discrete GPU | NVIDIA RTX A2000 Laptop GPU, 4,096 MiB |
| NVIDIA driver | 596.86 (`32.0.15.9686`) |
| Integrated GPU | Intel UHD Graphics |
| Intel driver | `32.0.101.7085` |

The laptop is a hybrid-GPU system. The automated WebGL session selected the
Intel UHD renderer even though Edge also held an NVIDIA graphics context.

### Software

| Item | Value |
|---|---|
| Python | CPython 3.10.6 |
| NumPy | 2.2.6 |
| FastAPI | 0.162.5 |
| Pydantic | 2.14.4 |
| pytest | 9.2.0 |
| Node.js | 22.23.2 |
| npm | 10.9.8 |
| Vite | 8.3.5 |
| Three.js | 0.186.1 |

The historical Phase 2 report used Python 3.12.14 and NumPy 2.5.4. Results in
this document are therefore the canonical baseline for this restored environment,
not a direct replacement for every historical timing.

## Initialization

Three fresh-process staged initializations were measured. Imports are excluded.

| Sample | Water data | Geography | Ecology | 10 deer | Total |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.0257 s | 10.2617 s | 0.0029 s | 0.6275 s | 10.9303 s |
| 2 | 0.0265 s | 12.8385 s | 0.0061 s | 0.9449 s | 13.8284 s |
| 3 | 0.0291 s | 12.4141 s | 0.0043 s | 0.7089 s | 13.1719 s |
| Median | 0.0265 s | **12.4141 s** | 0.0043 s | 0.7089 s | **13.1719 s** |

Geography generation accounts for more than 93% of staged cold initialization.
The first initialization in the historical creature benchmark measured 11.3264 s.
Once the canonical geography is cached, later worlds initialized in 0.7659 to
0.7986 s, dominated by creature spawning and navigation setup.

## Headless throughput

Command:

```powershell
.venv\Scripts\python.exe -u backend\tools\benchmark_creatures.py --days 1 --seed 7
```

Each day is 24,000 fixed ticks.

| Case | Animals | Wall time | Ticks/s |
|---|---:|---:|---:|
| Creature system bypassed | 10 allocated, `advance` disabled | 0.2034 s | 117,999 |
| Active system, empty roster | 0 | 0.4059 s | 59,134 |
| Active system | 1 | 2.4239 s | 9,901 |
| Active system | 10 | **12.6778 s** | **1,893** |

The incremental ten-deer cost relative to the active empty roster is 12.2719 s,
or approximately **51.13 µs per tick per deer**. The empty `CreatureSystem`
itself roughly doubles the ecosystem-only time, but remains small in absolute
terms.

Independent memory-instrumented runs measured 0.2798 s for the empty roster and
14.6478 s for ten deer. Those runs include measurement overhead and normal CPU
frequency/scheduling variation; the dedicated historical benchmark above is the
throughput reference.

## CPU profile by subsystem

One initialized seed-7 world with ten deer was profiled for 24,000 ticks.
Profiling increased wall time to 32.640 s and recorded 48.42 million calls.
The values below are cumulative times and overlap; they must not be added.

| Area/function | Calls | Cumulative time |
|---|---:|---:|
| `CreatureSystem.advance` | 24,000 | **31.688 s** |
| Segment walkability | 4,933 | **14.245 s** |
| A* planning | 20 | **11.925 s** |
| Physiology | 266,363 | **5.508 s** |
| Route advancement | 152,837 | **4.385 s** |
| Perception | 2,456 | **3.076 s** |
| Remaining-route validation | 177 | 2.204 s |
| Food request resolution | 7,492 | 1.178 s |
| Creature statistics | 24,000 | 1.166 s |
| Ecology advance | 24,000 | **0.349 s** |
| Consumption statistics refresh | 7,492 | 0.400 s |

The profile confirms that recurrent individual simulation is the dominant cost.
Navigation is expensive despite only 20 A* plans because each plan and route
validation repeatedly evaluates grid edges against water geometry. Perception is
called roughly once per decision and currently scans the complete 40 × 40 grid.
Physiology is cheaper than navigation in this trajectory, but its high call count
makes it a persistent population-proportional cost.

## Process memory

Memory was read from Windows `GetProcessMemoryInfo` in separate fresh processes.

| Case | After imports RSS | After initialization RSS | After 1 day RSS | Peak RSS |
|---|---:|---:|---:|---:|
| Empty roster | 27.04 MiB | 30.21 MiB | 30.55 MiB | 30.55 MiB |
| Ten deer | 26.64 MiB | 29.80 MiB | 31.61 MiB | **31.84 MiB** |

The useful measured increase over the imported Python process is about 3–5 MiB.
The Windows private commit counter was already approximately 499 MiB immediately
after imports and includes interpreter/DLL address-space commitments; it is not a
useful estimate of the world data alone. RSS values from separate processes also
contain normal sub-megabyte noise.

## WebSocket message sizes

Messages were built through `SimulationEngine.get_network_state()` and serialized
with the production `WorldStateMsg.model_dump_json()` path. Sizes are UTF-8 bytes;
the protocol currently applies no binary encoding or transport compression.

| Message | Bytes |
|---|---:|
| Initial full ecology + complete creatures | **174,336** |
| Ecosystem dynamic update | **123,732** |
| Compact weather/summary/revisions | **5,713** |
| Creature poses section | 6,996 |
| Creature status section | 7,404 |

At the current maximum one dynamic ecology update per second, the 200 m world can
therefore generate about 124 kB/s per connected client for that section alone.

## Deterministic reference fingerprints

Fingerprint algorithm:

1. `json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)`
2. UTF-8 encoding
3. SHA-256

| State | SHA-256 |
|---|---|
| Static ecosystem snapshot, seed 7 | `00c617062efbe5651c96faeadd92f1afc4aeb6eff80bbbbb6e8525c1b42cff07` |
| Initial complete world, seed 7 | `6f3fc968f68a729d5e46ae8abf2fdb163a156af7c316268320f130d1f453000e` |
| Day 1, seed 7, zero deer | `bf80d6f7f791378bd9611c510257c68bbc608673cbecbf56c28c3f7f2f2fe000` |
| Day 1, seed 7, ten deer | `345f2646e0e403639bc685ab2fe15d0fbaf8960914b3dc2e2bf0e283928b569e` |
| Day 1, seed 42, ten deer | `0c6ace050c8cf04899497883f5c33a6ffc7e4bf5c78693eb98535bd2884382c9` |

The seed-7 ten-deer day-1 hash exactly matches the previously documented Phase 2
reference. These fingerprints cover serialized authoritative state, including
RNG, routes, physiology, ecology, telemetry, clock, and configuration. The static
geography is also protected by its public static ecosystem fingerprint and the
canonical shared water dataset in the source commit.

## Graphics and VRAM

The isolated frontend and backend were served on ports 5174 and 8002. Playwright
used a visible 1366 × 768 page with `quality=medium&stats=1`; the WebGL canvas was
1106 × 724 at device pixel ratio 1. After warm-up, the scene overlay reported:

| Metric | Measured value |
|---|---:|
| FPS | **17.8** |
| Frame time | **56.2 ms** |
| Draw calls | 123 |
| Triangles | 8,808,280 |
| Terrain triangles | 214,984 |
| Tree triangles | 3,510,105 |
| Grass triangles | 203,010 |
| Rock triangles | 85,486 |
| Water triangles | 110 |
| Creature triangles | 20,980 |
| Geometries | 65 |
| Textures | 55 |

The renderer was:

```text
ANGLE (Intel, Intel(R) UHD Graphics, Direct3D11 vs_5_0 ps_5_0, D3D11)
```

This is a diagnostic automated-browser result, not the RTX A2000 reference.
The first sample was heavily throttled while the page warmed up; only the later
visible-page rolling sample is reported above. Browser automation, hybrid-GPU
routing, power state, and background applications were not controlled.

NVIDIA reported 1,306 MiB in use before the graphical attempt and up to 1,957 MiB
during it. Edge and Steam already held shared NVIDIA contexts, WebGL identified
the Intel GPU, and NVIDIA memory did not return immediately after closing the tab.
Consequently **no Genesis-specific VRAM value can be derived from this run**.
A reliable V2 comparison requires forcing both V1 and V2 onto the RTX A2000 in
the same visible browser session and recording before/after process-level GPU
memory with background GPU applications closed.

## Main bottlenecks

1. **Cold geography generation** — 10.26–12.84 s for only 1,600 cells and over
   93% of cold initialization.
2. **Per-animal recurrent work** — ten deer reduce throughput from 59,134 to
   1,893 ticks/s relative to an active empty roster.
3. **Navigation geometry** — walkability and A* dominate the profiled animal
   trajectory through repeated polygon and segment calculations.
4. **Physiology and movement cadence** — both scale with population and fixed
   ticks; batching would be a biological/deterministic change and is not assumed.
5. **Full-grid perception** — acceptable at 1,600 cells but directly exposed to
   the planned 25× grid growth.
6. **Full JSON ecology snapshots** — already 123,732 bytes at 1,600 cells and
   unsuitable for naive 40,000-cell scaling.
7. **Rendering density** — 8.8 million triangles at 200 m already limits the
   Intel renderer; naive area scaling is not viable.

## Limitations

- Timings are single-run or three-sample references, not statistical confidence
  intervals. CPU boost, thermals, antivirus, OneDrive, and background load were
  not controlled.
- Python and NumPy differ from the earlier Phase 2 benchmark environment.
- `cProfile` substantially changes absolute runtime; only relative cumulative
  hotspots should be interpreted.
- RSS is process-level and includes Python and imported native libraries.
- WebSocket sizes exclude framing overhead and any external proxy compression.
- Automated graphics used Intel UHD; RTX A2000 FPS and Genesis-specific VRAM
  remain unmeasured in this characterization.
- No 30-day or 90-day run was repeated because Step 0 already validated those
  deterministic paths and this step intentionally avoids redundant long runs.

## Reproduction commands

```powershell
# Headless population comparison
.venv\Scripts\python.exe -u backend\tools\benchmark_creatures.py --days 1 --seed 7

# Functional verification associated with this baseline
.venv\Scripts\python.exe -m pytest tests\ -m "not benchmark and not longrun"
cd frontend
npm.cmd test -- --run
npm.cmd run build
```

The staged initialization, Windows memory, protocol-size, fingerprint, and
`cProfile` commands were one-off read-only instrumentation recorded in the Step 1
execution log. They do not alter the repository or simulation state on disk.
