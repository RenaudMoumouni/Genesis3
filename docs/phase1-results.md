# Phase 1 — Dynamic Ecosystem Results

## Delivered Architecture

Python remains the sole simulation authority. A fixed 20 Hz clock advances
exactly 3.6 simulated seconds per tick. Seeded weather, soil moisture,
fertility, biomass, plant condition, resources, and stable resource patches
are serialized with exact accumulators. The canonical 5 m grid reuses the
200 × 200 m water geography and marks aquatic and shore-influenced cells.

WebSocket protocol v1 is unchanged and gains only optional
`modules.ecosystem` data. Initial connections receive coherent static and
dynamic snapshots. Regular messages carry weather and summaries; 1,600-cell
dynamic snapshots are revision-gated to at most 1 Hz. Slow clients are closed
and reconnect cleanly instead of blocking the broadcast loop.

Three.js consumes snapshots without simulating ecology. It renders
authoritative day/night lighting, local preset-bounded rain (400/1,000/2,000
streaks), procedural cloud cover, lightweight vegetation wind, lightning flashes, one
40 × 40 ecology texture, and biomass/biome-conditioned existing vegetation.

## Automated and Scientific Validation

- Backend: **126 passed**.
- Frontend: **69 passed** across 15 files.
- Production build: passed; JavaScript 775.22 kB minified / 210.79 kB gzip.
- 30 simulated days: **3.349 s** headless.
- 90 simulated days: **9.571 s**; SHA-256
  `c7e0ec3bb053b03c32f614e3df5b097698d9a10282c590c28bd534fa497271ac`.
- Long runs verify finite bounded arrays, multiple weather regimes, rain/soil
  response, biomass growth and loss, same-seed equality, and exact save/restore.
- Threaded 5× after catch-up scheduling: **299 ticks / 3.002 s = 99.6 ticks/s**.
- Payloads: full initial **172,210 B**; dynamic spatial **102,663 B**; compact
  weather/summary **6,286 B**. No deltas or binary dependency were added.

## Browser Validation

Validated in real Edge/WebGL at 1798 × 1113. The browser reported Intel UHD
Graphics, not the RTX A2000, so these FPS values are diagnostic only:

| Medium scene | FPS | Calls | Triangles | Textures |
|---|---:|---:|---:|---:|
| Cloudy daylight | 8.2 | 114 | 8,787,238 | 48 |
| Storm/heavy rain | 3.4 | 114 | 8,787,238 | 48 |

Low/Medium/High budgets and lifecycle behavior are covered by automated tests.
Final FPS calibration for all presets must be repeated on the RTX A2000; no
60 FPS claim is made from this Intel/browser-automation session.

Representative captures:

- [Cloudy daylight](screenshots/phase1/day-cloudy-medium.png)
- [Night](screenshots/phase1/night-stable-medium.png)
- [Storm and heavy rain](screenshots/phase1/storm-medium.png)

## Remaining Limitations

- The cloud layer and water remain intentionally inexpensive approximations.
- Rain has no collision, puddles, or fluid simulation.
- Frontend candidate positions are deterministic render data, not ecological state.
- The production bundle still emits Vite's >500 kB chunk warning.
- No creatures, hydration behavior, or Phase 2 work was started.
