# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Genesis 3 — artificial life simulator with 3D natural ecosystem rendering. Monorepo with Python backend and Vue 3 frontend.

## Architecture

- **Backend** (`backend/genesis/`): Python 3.12, FastAPI. Sole source of truth for world state. Simulation runs in a background thread; all mutation goes through a command queue (`engine.enqueue()`). WebSocket broadcasts state at 20 Hz.
- **Frontend** (`frontend/src/`): Vue 3, TypeScript, Three.js, Pinia. Receives world state via WebSocket, renders 3D scene, sends user commands. Three.js scene (`src/scene/`) is plain TypeScript classes, decoupled from Vue.
- **Protocol**: Versioned JSON WebSocket messages (v1). Types mirrored in `backend/genesis/protocol/messages.py` and `frontend/src/protocol/messages.ts`.

## Commands

```bash
# Backend
cd backend && pip install -e ".[dev]"
uvicorn genesis.main:app --port 8001 --app-dir backend --reload

# Frontend
cd frontend && npm install
npm run dev          # dev server on :5173
npm run build        # production build
npx vue-tsc --noEmit # type check

# Tests
python -m pytest tests/ -v                    # all backend tests (from repo root)
python -m pytest tests/test_clock.py -v       # single test file
python -m pytest tests/test_clock.py::test_clock_determinism -v  # single test
```

## Key Conventions

- Backend port: **8001** (8000 occupied on dev machine)
- Simulation engine uses **command queue** — never call engine methods directly from WS handlers; use `engine.enqueue("action", value)`
- All simulation randomness through `numpy.random.default_rng(seed)` on `SimulationClock.rng` — deterministic
- Three.js modules export `create*()` factories returning `{ ..., dispose() }` — always call dispose on cleanup
- Quality presets in `SceneManager` constructor: `'low' | 'medium' | 'high'`
- Vue components are small and focused; Three.js logic stays out of `.vue` files
- `conftest.py` adds `backend/` to sys.path — tests import `genesis.*` directly
- pytest-asyncio in strict mode for async tests
