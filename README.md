# Genesis 3

Artificial life simulator and natural ecosystem with realistic 3D rendering.

## Prerequisites

- Python 3.12+
- Node.js 22+

## Quick Start (Windows)

```bash
# Backend
python -m venv .venv
.venv\Scripts\activate
pip install -e "backend\.[dev]"
uvicorn genesis.main:app --port 8001 --app-dir backend --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 — the 3D world should appear with a green "Connected" indicator.

## Architecture

- **Backend** (Python/FastAPI): deterministic simulation engine, sole source of truth for world state
- **Frontend** (Vue 3/Three.js): 3D rendering and UI, receives state via WebSocket
- **Protocol**: versioned JSON WebSocket messages (v1)
- **Communication**: backend streams world state at 20 Hz; frontend sends commands (pause/resume/speed)

## Tests

```bash
python -m pytest tests/ -v
cd frontend
npm test -- --run
npm run build
```

## Phase 1 Dynamic Ecosystem

Python now owns deterministic simulated time, non-cyclic weather episodes, a
40 × 40 soil/biomass/resource grid, and derived plant-resource patches. The
additive WebSocket v1 module streams compact weather and summaries at the
normal world cadence and spatial snapshots at most once per second. Three.js
renders day/night lighting, local rain, clouds, wind, lightning, terrain
moisture, and grid-driven vegetation without advancing ecological state.

Use the existing controls for pause and 0.5×/1×/2×/5×. Add `?stats=1` to show
render statistics; select a preset with `?quality=low|medium|high`. See the
[Phase 1 validation report](docs/phase1-results.md).

## Phase 0.5 Rendering Foundation

The deterministic simulation, pause/resume, speed controls, and WebSocket v1
remain intact. The renderer now uses optimized CC0 tree, grass, and rock GLBs,
PBR ground textures, HDR environment lighting, animated water normals,
deterministic clustered placement, distance buckets, and quality presets.

Add `?stats=1` to the frontend URL to show FPS, frame time, draw calls,
triangles, GPU resources, viewport, and the browser-reported GPU. See the
[Phase 0.5 results](docs/phase05-results.md) and
[asset provenance](frontend/public/assets/ASSET_LICENSES.md).

### Remaining limitations

- Water has no planar reflections or refraction pass
- Cloud geometry is a deliberately low-cost local shader layer
- Vegetation candidate positions remain frontend-owned; Python controls their ecological visibility and condition
- Three.js bundle is ~774 KB minified (210 KB gzip); code-splitting is not yet applied
