# Phase 2 — First Creatures Results

## Implemented architecture

Python owns ten deterministic roe-deer herbivores through `CreatureSystem`.
Perception, rule-based decisions, A* grid navigation, continuous metric movement,
physiology, resource consumption, mortality, telemetry, and save restoration are
separate modules. Plant biomass and the canonical water polygons remain the
navigation and resource authorities. WebSocket v1 adds optional complete
species, pose (maximum 10 Hz), status, and summary (maximum 1 Hz) sections.
Three.js only interpolates poses and selects animations from backend behavior.

## Calibrated behavior

No coefficient was changed after diagnosis. Across seeds 1, 7, and 42, every
animal survived seven favorable simulated days; exploration, directed travel,
eating, drinking, and rest all occurred, with no stuck detections. For seed 42,
mean energy remained 0.78–0.79 and mean hydration 0.53–0.67. After seven days,
the population had consumed 163.04 kg, travelled 73,595.02 m, and completed 77
drinking episodes. A controlled world without food or accessible banks produced
deterministic mortality for the complete population.

The equal-seed 30-day comparison matched exactly, including RNG, routes,
physiology, ecology, and telemetry; a different seed produced a different
trajectory. Runtime was 656.00 s for two 30-day worlds plus a seven-day contrast
world on the development machine. One day measured 9.81 s after initialization,
or approximately 2,447 simulation ticks/s. The 90-day continuous versus
45-day-save/restore-45-day comparison also matched exactly in 1,941.80 s.

## Deer asset

The Quaternius deer is CC0. The reproducible pipeline reduces the verified
source from 3,288,813 to 944,240 bytes and from seven materials/primitives to
one, while preserving 2,098 triangles, one skin, finite bounds, and the six
required clips. Ten animals therefore add about 20,980 triangles and 10 draw
calls. See [phase2-deer-asset-report.md](phase2-deer-asset-report.md).

## Automated validation

- Favorable survival: three seeds × seven days passed in 196.81 s.
- Controlled mortality: deterministic complete mortality passed in 41.07 s.
- Thirty-day determinism and seed variability passed in 656.00 s.
- Ninety-day split-save restoration passed exactly in 1,941.80 s.
- The Phase 1 ecosystem-only 90-day benchmark remains below 30 seconds and
  restores exactly. Long Phase 2 simulations and performance benchmarks are
  explicit opt-in groups so the normal functional suite stays short.
- Frontend: 96 tests passed across 20 files.
- Production build and `asset:deer:verify` pass; Vite retains the existing
  warning for a JavaScript chunk larger than 500 kB.

## Browser validation

A real Edge session loaded the complete scene, ten animated deer, the
individual inspector, and authoritative behavior updates. The inspector
confirmed exploration and eating, with food totals and physiology updating
from backend snapshots. The Medium capture on the NVIDIA RTX A2000 Laptop GPU
reported 60 FPS / 16.7 ms at 960 x 1081, 123 draw calls, and 8,808,280
triangles; creatures accounted for 20,980 triangles. This is a spot check in
Edge, not a Firefox or full-resolution hardware certification.

- [Medium population and render statistics](screenshots/phase2/medium-population.jpg)
- [Individual creature inspector](screenshots/phase2/creature-inspector.jpg)
- [Authoritative eating state](screenshots/phase2/creature-eating.jpg)

## Performance and limitations

The browser statistics overlay reports the creature triangle category and the
existing FPS, frame time, draw calls, geometry, texture, viewport, and GPU data.
The presets were loaded independently and retained their configured vegetation,
shadow, and weather budgets; exact totals vary with camera-dependent LOD. The
RTX A2000 spot check above does not replace the requested Firefox measurement.
Headless throughput is substantially slower than Phase 1. Profiling attributes
the recurring cost to physiology, movement, polygon validation, ecological
consumption, and route planning together; A* is not the sole cause. Tick
batching remains deferred because it can change bit-exact biological results.

There is no reproduction, genetics, neural controller, learning, predator,
social spacing, or terrain-slope navigation. The rule controller is deliberately
small and interchangeable. Creature altitude is visual-only terrain sampling;
Python navigation uses the authoritative ecology grid and water polygons.

## Local launch

From the repository root, use two terminals:

```powershell
.venv\Scripts\python.exe -m uvicorn genesis.main:app --port 8001 --app-dir backend --reload
cd frontend
npm run dev
```

Open `http://localhost:5173/?quality=medium&stats=1`. Low and High are selected
with `quality=low` and `quality=high`.
