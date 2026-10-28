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

## Phase 0.5 Scope

The deterministic simulation, pause/resume, speed controls, and WebSocket v1
remain intact. The renderer now uses optimized CC0 tree, grass, and rock GLBs,
PBR ground textures, HDR environment lighting, animated water normals,
deterministic clustered placement, distance buckets, and quality presets.

Add `?stats=1` to the frontend URL to show FPS, frame time, draw calls,
triangles, GPU resources, viewport, and the browser-reported GPU. See the
[Phase 0.5 results](docs/phase05-results.md) and
[asset provenance](frontend/public/assets/ASSET_LICENSES.md).

### Limitations

- Water has no planar reflections or refraction pass
- No day/night cycle
- Vegetation placement is still frontend-owned pending validated Phase 1 biome data
- Three.js bundle is ~731 KB minified (197 KB gzip); code-splitting is not yet applied
