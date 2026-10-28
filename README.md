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
```

## Phase 0 Scope

Procedural terrain, vegetation (InstancedMesh), water, sky, shadows. Simulation clock with deterministic ticking, pause/resume, configurable speed, serializable snapshots. No creatures, genetics, or neural networks yet.

### Limitations

- Water is a flat semi-transparent plane (no reflections/refractions)
- No day/night cycle
- No LOD or distance culling yet (prepared for in scene architecture)
- Three.js bundle is ~636 KB minified (169 KB gzip) — code-splitting not yet applied
