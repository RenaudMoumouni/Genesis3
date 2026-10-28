# Genesis 3 — Phase 0 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bootstrap a monorepo with a Python simulation engine (clock, tick, pause, serializable world) connected via versioned WebSocket to a Vue 3 / Three.js frontend rendering a procedural nature scene, with a polished UI shell.

**Architecture:** Backend is the single source of truth — a FastAPI server runs a deterministic tick-based simulation loop and streams world state over WebSocket. Frontend is a Vue 3 SPA that renders state into a Three.js scene and sends user commands back. The simulation runs headless; the browser is optional.

**Tech Stack:** Python 3.10+ / FastAPI / NumPy / Pytest — Vue 3 / TypeScript / Vite / Three.js / Pinia

**Spec:** User prompt (Phase 0 spec in conversation)

## Global Constraints

- Python 3.10+ (3.11+ preferred), FastAPI, NumPy, Pytest. No PyTorch yet.
- Vue 3, TypeScript strict, Vite, Three.js, Pinia. No extra deps without justification.
- Backend is sole source of truth. No mock/fake data in frontend replacing backend state.
- Simulation must run without a browser connected.
- WebSocket protocol must be versioned.
- World snapshots must be complete and deterministic (same seed → same state).
- Scene must stay fluid on RTX A2000 4 GB: InstancedMesh, shared geometries, reasonable textures, configurable shadows, capped pixel ratio.
- No neural networks, reproduction, or genetics in Phase 0.
- GPU resources and event listeners must be cleaned up on unmount.

## Review Focus

1. **Determinism under speed changes** — changing simulation speed mid-run must not alter the sequence of world states for the same seed; only the wall-clock pace changes.
2. **WebSocket reconnection race** — if the backend restarts mid-simulation, the frontend must not render stale state or duplicate event handlers after reconnect.
3. **GPU resource leaks** — navigating away from the viewport or hot-reloading must dispose geometries, materials, textures, and renderer; no orphaned WebGL contexts.
4. **Large vegetation instance count** — 10 000+ instanced meshes must not tank frame rate; the plan should test with a realistic count, not just 10.
5. **Clock serialization round-trip** — serialize → deserialize → continue must produce identical subsequent ticks to never-serialized run.

---

## File Structure

```
genesis3/
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   ├── index.html
│   ├── env.d.ts
│   └── src/
│       ├── main.ts
│       ├── App.vue
│       ├── style.css
│       ├── protocol/
│       │   └── messages.ts           # WS message types (versioned)
│       ├── stores/
│       │   ├── simulation.ts         # Pinia: world state, sim controls
│       │   └── connection.ts         # Pinia: WS connection status
│       ├── composables/
│       │   └── useWebSocket.ts       # WS connect/reconnect/send
│       ├── scene/
│       │   ├── SceneManager.ts       # Orchestrates Three.js lifecycle
│       │   ├── Terrain.ts            # Heightmap-based terrain mesh
│       │   ├── Vegetation.ts         # InstancedMesh grass + trees
│       │   ├── Water.ts              # Reflective water plane
│       │   ├── Sky.ts                # Sky dome + directional light + shadows
│       │   └── CameraController.ts   # Orbit/free camera
│       └── components/
│           ├── TopBar.vue
│           ├── SidePanel.vue
│           ├── SimControls.vue
│           ├── ConnectionIndicator.vue
│           └── ViewportCanvas.vue    # Mounts Three.js canvas
├── backend/
│   ├── pyproject.toml
│   └── genesis/
│       ├── __init__.py
│       ├── main.py                   # FastAPI app, WS endpoint, startup
│       ├── simulation/
│       │   ├── __init__.py
│       │   ├── clock.py              # SimulationClock
│       │   ├── engine.py             # SimulationEngine (tick loop)
│       │   └── world.py              # WorldState (serializable)
│       ├── protocol/
│       │   ├── __init__.py
│       │   └── messages.py           # Pydantic message schemas
│       └── modules/
│           └── __init__.py           # Future: ecosystem, creatures, etc.
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_clock.py
│   ├── test_engine.py
│   ├── test_world.py
│   ├── test_protocol.py
│   └── test_app.py
├── assets/                           # Future: textures, models
├── docs/
├── CLAUDE.md
└── README.md
```

---

### Task 1: Monorepo Scaffolding

**Files:**
- Create: `README.md`, `.gitignore`
- Create: `backend/pyproject.toml`
- Create: `backend/genesis/__init__.py`
- Create: `frontend/` (Vite scaffold)
- Create: `assets/`, `docs/`

**Interfaces:**
- Consumes: nothing
- Produces: buildable frontend (`npm run build`), installable backend (`pip install -e ".[dev]"`)

- [ ] **Step 1: Initialize git repo**

```bash
cd genesis3
git init
```

- [ ] **Step 2: Create `.gitignore`**

Cover Python (`__pycache__`, `.venv`, `*.egg-info`, `.pytest_cache`), Node (`node_modules`, `dist`), IDE (`.vscode`, `.idea`), OS (`.DS_Store`, `Thumbs.db`).

- [ ] **Step 3: Create `backend/pyproject.toml`**

```toml
[project]
name = "genesis3"
version = "0.1.0"
requires-python = ">=3.10"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.30",
    "numpy>=1.26",
    "websockets>=12.0",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-asyncio>=0.24", "httpx>=0.27"]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.backends._legacy:_Backend"
```

- [ ] **Step 4: Create `backend/genesis/__init__.py`**

Empty file.

- [ ] **Step 5: Scaffold frontend with Vite**

```bash
npm create vite@latest frontend -- --template vue-ts
cd frontend && npm install
npm install three pinia
npm install -D @types/three
```

- [ ] **Step 6: Create `assets/` and `tests/__init__.py`**

Empty directories/files for future use.

- [ ] **Step 7: Install backend in dev mode and verify**

```bash
cd backend && pip install -e ".[dev]"
```

- [ ] **Step 8: Verify frontend builds**

```bash
cd frontend && npm run build
```

- [ ] **Step 9: Create `README.md`**

Project name, one-line description, start commands for both frontend and backend.

- [ ] **Step 10: Commit**

```bash
git add -A
git commit -m "feat: scaffold monorepo with Vue 3/Vite frontend and Python/FastAPI backend"
```

---

### Task 2: Simulation Clock, Engine & World State

**Files:**
- Create: `backend/genesis/simulation/__init__.py`
- Create: `backend/genesis/simulation/clock.py`
- Create: `backend/genesis/simulation/engine.py`
- Create: `backend/genesis/simulation/world.py`
- Create: `tests/conftest.py`
- Create: `tests/test_clock.py`
- Create: `tests/test_engine.py`
- Create: `tests/test_world.py`

**Interfaces:**
- Consumes: nothing
- Produces:
  - `SimulationClock(seed: int, tick_rate: float = 20.0)` with `.tick() -> None`, `.time -> float`, `.tick_count -> int`, `.dt -> float`, `.to_dict() -> dict`, `@classmethod from_dict(data: dict) -> SimulationClock`
  - `WorldState(seed: int)` with `.to_dict() -> dict`, `@classmethod from_dict(data: dict) -> WorldState`, `.tick_count -> int`, `.time -> float`
  - `SimulationEngine(seed: int)` with `.start() -> None`, `.stop() -> None`, `.pause() -> None`, `.resume() -> None`, `.set_speed(multiplier: float) -> None`, `.get_state() -> dict`, `.load_state(data: dict) -> None`, `.running -> bool`, `.paused -> bool`, `.speed -> float`

- [ ] **Step 1: Write clock tests in `tests/test_clock.py`**

```python
from genesis.simulation.clock import SimulationClock

def test_clock_determinism():
    """Same seed produces identical tick sequence."""
    c1 = SimulationClock(seed=42)
    c2 = SimulationClock(seed=42)
    for _ in range(100):
        c1.tick()
        c2.tick()
    assert c1.time == c2.time
    assert c1.tick_count == c2.tick_count

def test_clock_tick_increments():
    c = SimulationClock(seed=1, tick_rate=20.0)
    c.tick()
    assert c.tick_count == 1
    assert c.time == pytest.approx(1.0 / 20.0)

def test_clock_serialization_roundtrip():
    c1 = SimulationClock(seed=42)
    for _ in range(50):
        c1.tick()
    data = c1.to_dict()
    c2 = SimulationClock.from_dict(data)
    # Continue both for 50 more ticks
    for _ in range(50):
        c1.tick()
        c2.tick()
    assert c1.time == c2.time
    assert c1.tick_count == c2.tick_count
```

- [ ] **Step 2: Run tests — expect FAIL (module not found)**

```bash
cd backend && python -m pytest ../tests/test_clock.py -v
```

- [ ] **Step 3: Implement `SimulationClock` in `backend/genesis/simulation/clock.py`**

Uses a NumPy `default_rng(seed)` for deterministic random. Fixed `dt = 1.0 / tick_rate`. Each `tick()` increments `tick_count` by 1 and `time` by `dt`. RNG state is part of serialization so restored clocks produce identical random sequences.

- [ ] **Step 4: Run clock tests — expect PASS**

```bash
cd backend && python -m pytest ../tests/test_clock.py -v
```

- [ ] **Step 5: Write world state tests in `tests/test_world.py`**

```python
from genesis.simulation.world import WorldState

def test_world_serialization_roundtrip():
    w = WorldState(seed=42)
    data = w.to_dict()
    w2 = WorldState.from_dict(data)
    assert w2.to_dict() == data

def test_world_initial_state():
    w = WorldState(seed=42)
    assert w.tick_count == 0
    assert w.time == 0.0
```

- [ ] **Step 6: Implement `WorldState` in `backend/genesis/simulation/world.py`**

Wraps a `SimulationClock` plus a dict of module states (empty in Phase 0). `to_dict()` returns complete snapshot. `from_dict()` reconstructs identically.

- [ ] **Step 7: Run world tests — expect PASS**

- [ ] **Step 8: Write engine tests in `tests/test_engine.py`**

```python
from genesis.simulation.engine import SimulationEngine
import time

def test_engine_pause_resume():
    e = SimulationEngine(seed=42)
    e.start()
    time.sleep(0.15)
    e.pause()
    count_at_pause = e.get_state()["clock"]["tick_count"]
    time.sleep(0.1)
    assert e.get_state()["clock"]["tick_count"] == count_at_pause
    e.resume()
    time.sleep(0.15)
    e.stop()
    assert e.get_state()["clock"]["tick_count"] > count_at_pause

def test_engine_speed():
    e = SimulationEngine(seed=42)
    e.set_speed(2.0)
    assert e.speed == 2.0

def test_engine_state_roundtrip():
    e1 = SimulationEngine(seed=42)
    e1.start()
    time.sleep(0.15)
    e1.pause()
    state = e1.get_state()
    e2 = SimulationEngine(seed=42)
    e2.load_state(state)
    assert e2.get_state()["clock"]["tick_count"] == state["clock"]["tick_count"]
    e1.stop()
```

- [ ] **Step 9: Implement `SimulationEngine` in `backend/genesis/simulation/engine.py`**

Runs tick loop in a background thread at `tick_rate * speed` Hz. `pause()` blocks the loop. `stop()` joins the thread. `get_state()` / `load_state()` delegate to `WorldState`. Thread-safe via a `threading.Lock` on world access and a `threading.Event` for pause.

- [ ] **Step 10: Run all engine tests — expect PASS**

```bash
cd backend && python -m pytest ../tests/ -v
```

- [ ] **Step 11: Commit**

```bash
git add backend/genesis/simulation/ tests/test_clock.py tests/test_engine.py tests/test_world.py tests/conftest.py tests/__init__.py
git commit -m "feat: simulation clock, engine, and world state with deterministic ticking"
```

---

### Task 3: WebSocket Protocol & FastAPI Server

**Files:**
- Create: `backend/genesis/protocol/__init__.py`
- Create: `backend/genesis/protocol/messages.py`
- Create: `backend/genesis/main.py`
- Create: `backend/genesis/modules/__init__.py`
- Create: `tests/test_protocol.py`
- Create: `tests/test_app.py`

**Interfaces:**
- Consumes: `SimulationEngine` from Task 2
- Produces:
  - FastAPI app at `genesis.main:app` with `GET /` health check, `WS /ws` endpoint
  - Protocol v1 messages: `WorldStateMsg`, `CommandMsg` (pause/resume/set_speed), `ErrorMsg`
  - `PROTOCOL_VERSION = 1`
  - Run with: `uvicorn genesis.main:app --host 0.0.0.0 --port 8000`

- [ ] **Step 1: Write protocol tests in `tests/test_protocol.py`**

```python
from genesis.protocol.messages import (
    WorldStateMsg, CommandMsg, parse_client_message, PROTOCOL_VERSION
)

def test_protocol_version_present():
    assert PROTOCOL_VERSION == 1

def test_world_state_msg_serialization():
    msg = WorldStateMsg(clock={"tick_count": 10, "time": 0.5}, modules={})
    data = msg.model_dump()
    assert data["type"] == "world_state"
    assert data["protocol"] == PROTOCOL_VERSION

def test_parse_pause_command():
    raw = {"type": "command", "action": "pause", "protocol": 1}
    cmd = parse_client_message(raw)
    assert isinstance(cmd, CommandMsg)
    assert cmd.action == "pause"

def test_parse_invalid_rejects():
    import pytest
    with pytest.raises(ValueError):
        parse_client_message({"type": "unknown"})
```

- [ ] **Step 2: Run tests — expect FAIL**

- [ ] **Step 3: Implement protocol messages in `backend/genesis/protocol/messages.py`**

Pydantic v2 models. `WorldStateMsg(type="world_state", protocol=PROTOCOL_VERSION, clock=dict, modules=dict)`. `CommandMsg(type="command", protocol=int, action=Literal["pause","resume","set_speed"], value=Optional[float])`. `parse_client_message(data: dict) -> CommandMsg` validates and raises `ValueError` on bad input.

- [ ] **Step 4: Run protocol tests — expect PASS**

- [ ] **Step 5: Write app tests in `tests/test_app.py`**

```python
import pytest
from httpx import AsyncClient, ASGITransport
from genesis.main import app

@pytest.mark.asyncio
async def test_health_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/")
        assert resp.status_code == 200
        assert "genesis" in resp.json()["name"].lower()

@pytest.mark.asyncio
async def test_app_starts():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/")
        assert resp.status_code == 200
```

- [ ] **Step 6: Implement `backend/genesis/main.py`**

FastAPI app with:
- `GET /` → `{"name": "Genesis 3", "version": "0.1.0"}`
- `WS /ws` → on connect: start sending `WorldStateMsg` every tick; on message: parse as `CommandMsg` and dispatch to engine (`pause`, `resume`, `set_speed`); on disconnect: clean up client. Engine is a module-level singleton created on startup via `@app.on_event("startup")`. CORS middleware for local dev.

- [ ] **Step 7: Create `backend/genesis/modules/__init__.py`**

Docstring only: future home of ecosystem, creatures, genetics, intelligence, experiments modules.

- [ ] **Step 8: Run all tests — expect PASS**

```bash
cd backend && python -m pytest ../tests/ -v
```

- [ ] **Step 9: Manual smoke test — start server**

```bash
cd backend && uvicorn genesis.main:app --reload
```

Verify `http://localhost:8000` returns health JSON.

- [ ] **Step 10: Commit**

```bash
git add backend/genesis/main.py backend/genesis/protocol/ backend/genesis/modules/ tests/test_protocol.py tests/test_app.py
git commit -m "feat: FastAPI server with versioned WebSocket protocol"
```

---

### Task 4: Three.js Procedural Nature Scene

**Files:**
- Create: `frontend/src/scene/SceneManager.ts`
- Create: `frontend/src/scene/Terrain.ts`
- Create: `frontend/src/scene/Vegetation.ts`
- Create: `frontend/src/scene/Water.ts`
- Create: `frontend/src/scene/Sky.ts`
- Create: `frontend/src/scene/CameraController.ts`

**Interfaces:**
- Consumes: Three.js
- Produces:
  - `SceneManager` class with `constructor(canvas: HTMLCanvasElement)`, `.dispose() -> void`, `.resize() -> void`, `.animate() -> void` (internal RAF loop)
  - Each sub-module exports a `create*(): THREE.Object3D` factory and a `dispose*(): void` cleanup
  - `CameraController` wraps OrbitControls with WASD/arrow keys for free camera

- [ ] **Step 1: Implement `Sky.ts`**

Export `createSky(scene: THREE.Scene): { light: THREE.DirectionalLight, sky: THREE.Mesh, dispose: () => void }`.

Use a large sphere with gradient shader (or hemisphere light + simple sky color) for sky dome. One `DirectionalLight` with `castShadow = true`, shadow map 2048×2048, positioned to simulate sun at ~45°. One `HemisphereLight` for ambient fill.

- [ ] **Step 2: Implement `Terrain.ts`**

Export `createTerrain(): { mesh: THREE.Mesh, heightAt: (x: number, z: number) => number, dispose: () => void }`.

Generate a `PlaneGeometry(200, 200, 128, 128)` with vertex displacement from simplex/perlin noise (implement a simple 2D noise function — ~15 lines — or use `Math.sin/cos` superposition for rolling hills). Compute normals. `MeshStandardMaterial` with green-brown color. `receiveShadow = true`.

`heightAt(x, z)` samples the same noise function for placing objects.

- [ ] **Step 3: Implement `Vegetation.ts`**

Export `createVegetation(heightAt: (x: number, z: number) => number): { group: THREE.Group, dispose: () => void }`.

**Grass:** `InstancedMesh` with a simple blade geometry (two triangles), 5000–8000 instances scattered via seeded random on the terrain. Color variation via instance color attribute.

**Trees:** `InstancedMesh` with merged trunk (cylinder) + canopy (sphere/cone) geometry, 200–400 instances. Placed on terrain using `heightAt`. Both cast shadows.

Scale instance counts for RTX A2000 budget.

- [ ] **Step 4: Implement `Water.ts`**

Export `createWater(): { mesh: THREE.Mesh, dispose: () => void }`.

A flat `PlaneGeometry` at a low Y level (slightly below mean terrain height) with a semi-transparent blue `MeshStandardMaterial` (opacity ~0.6, roughness 0.1, metalness 0.3). Simple — no reflections/refractions in Phase 0.

- [ ] **Step 5: Implement `CameraController.ts`**

Export `createCameraController(camera: THREE.PerspectiveCamera, canvas: HTMLCanvasElement): { update: () => void, dispose: () => void }`.

Wrap Three.js `OrbitControls`. Enable damping. Set reasonable min/max distance and polar angle. The camera starts elevated looking down at the terrain center.

- [ ] **Step 6: Implement `SceneManager.ts`**

```typescript
class SceneManager {
  constructor(canvas: HTMLCanvasElement)  // creates renderer, scene, camera, all sub-modules
  dispose(): void                         // disposes everything, stops RAF
  resize(): void                          // updates camera aspect + renderer size
}
```

`WebGLRenderer` with: `antialias: true`, `pixelRatio` capped at 2, shadow map enabled (`PCFSoftShadowMap`). Calls each module's create function, adds to scene. Runs `requestAnimationFrame` loop calling `controls.update()` and `renderer.render()`.

Listens to `window resize` → `this.resize()`. Stores all disposables for cleanup.

- [ ] **Step 7: Visual smoke test**

Temporarily mount SceneManager in App.vue with a full-screen canvas. Run `npm run dev`, open browser, verify: terrain with hills visible, grass and trees rendered, water plane, sky with lighting and shadows, camera orbits with mouse. Check DevTools for WebGL errors. Revert the temporary mount.

- [ ] **Step 8: Commit**

```bash
git add frontend/src/scene/
git commit -m "feat: procedural 3D nature scene with terrain, vegetation, water, sky"
```

---

### Task 5: Frontend UI Shell & Pinia Stores

**Files:**
- Create: `frontend/src/protocol/messages.ts`
- Create: `frontend/src/stores/simulation.ts`
- Create: `frontend/src/stores/connection.ts`
- Create: `frontend/src/composables/useWebSocket.ts`
- Create: `frontend/src/components/ViewportCanvas.vue`
- Create: `frontend/src/components/TopBar.vue`
- Create: `frontend/src/components/SidePanel.vue`
- Create: `frontend/src/components/SimControls.vue`
- Create: `frontend/src/components/ConnectionIndicator.vue`
- Modify: `frontend/src/App.vue`
- Modify: `frontend/src/main.ts`
- Modify: `frontend/src/style.css`

**Interfaces:**
- Consumes: `SceneManager` from Task 4
- Produces:
  - `useSimulationStore()` — Pinia store: `worldState`, `time`, `tickCount`, `speed`, `paused`, `updateState(data)`, `setPaused(v)`, `setSpeed(v)`
  - `useConnectionStore()` — Pinia store: `connected`, `setConnected(v)`
  - `useWebSocket(url: string)` — composable: `send(msg)`, `connect()`, `disconnect()`, auto-reconnect, feeds stores
  - Full layout: top bar + 3D viewport (center) + side panel (right)

- [ ] **Step 1: Implement `frontend/src/protocol/messages.ts`**

```typescript
export const PROTOCOL_VERSION = 1
export type ServerMessage = { type: "world_state"; protocol: number; clock: ClockState; modules: Record<string, unknown> }
export type ClientMessage = { type: "command"; protocol: number; action: "pause" | "resume" | "set_speed"; value?: number }
export interface ClockState { tick_count: number; time: number; speed: number; paused: boolean }
```

- [ ] **Step 2: Implement Pinia stores**

`simulation.ts`: state holds `clock: ClockState | null`, `modules: Record<string, unknown>`. Actions: `updateFromServer(msg: ServerMessage)`, `reset()`. Getters: `time`, `tickCount`, `speed`, `paused`.

`connection.ts`: state holds `status: 'disconnected' | 'connecting' | 'connected'`. Actions: `setStatus(s)`.

- [ ] **Step 3: Implement `useWebSocket.ts` composable**

Takes `url: string`. Returns `{ send, connect, disconnect }`. On message → parse JSON → `simulationStore.updateFromServer()`. On open → `connectionStore.setStatus('connected')`. On close → `setStatus('disconnected')`, schedule reconnect (exponential backoff, max 5s). On reconnect, resend nothing — backend streams state on connect. Cleans up on `onUnmounted`.

- [ ] **Step 4: Implement `ViewportCanvas.vue`**

Template: single `<canvas ref="canvasRef">`. On mounted: create `SceneManager(canvas)`. On unmounted: `sceneManager.dispose()`. Expose nothing — purely encapsulates the Three.js lifecycle.

- [ ] **Step 5: Implement `TopBar.vue`**

Displays: "Genesis 3" title (left), `ConnectionIndicator` (right), simulated time formatted as `Day X — HH:MM` from store (center-right).

- [ ] **Step 6: Implement `ConnectionIndicator.vue`**

A colored dot (green/yellow/red) + text label based on `connectionStore.status`.

- [ ] **Step 7: Implement `SimControls.vue`**

Pause/play toggle button, speed selector (0.5×, 1×, 2×, 5×). Each button calls `useWebSocket().send()` with the appropriate `CommandMsg`.

- [ ] **Step 8: Implement `SidePanel.vue`**

Right-side panel, collapsible. Contains `SimControls` at top. Below: placeholder sections for future modules (just headers: "Ecosystem", "Creatures", "Experiments" — no content).

- [ ] **Step 9: Implement `App.vue` layout and `style.css`**

Layout: CSS Grid — `TopBar` fixed top, `ViewportCanvas` fills remaining center, `SidePanel` fixed right (280px). Dark theme. `style.css` sets `html, body { margin: 0; height: 100%; overflow: hidden; background: #1a1a2e; color: #e0e0e0; font-family: system-ui; }`.

- [ ] **Step 10: Wire up `main.ts`**

```typescript
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
const app = createApp(App)
app.use(createPinia())
app.mount('#app')
```

- [ ] **Step 11: Verify frontend builds and renders**

```bash
cd frontend && npm run build
npm run dev
```

Open browser — verify layout renders: top bar, 3D viewport with scene, side panel with controls. Connection indicator should show disconnected (backend not running).

- [ ] **Step 12: Commit**

```bash
git add frontend/src/
git commit -m "feat: UI shell with Pinia stores, WebSocket composable, and component layout"
```

---

### Task 6: Frontend ↔ Backend Integration

**Files:**
- Modify: `frontend/src/composables/useWebSocket.ts` (connect to real backend URL)
- Modify: `frontend/src/components/SimControls.vue` (wire send)
- Modify: `frontend/vite.config.ts` (proxy WS in dev)
- Modify: `backend/genesis/main.py` (broadcast loop tuning)

**Interfaces:**
- Consumes: everything from Tasks 2–5
- Produces: working end-to-end: start backend → start frontend → 3D scene renders, sim controls work, connection indicator is green, time display ticks

- [ ] **Step 1: Configure Vite dev proxy for WebSocket**

In `vite.config.ts`:
```typescript
server: {
  proxy: {
    '/ws': { target: 'ws://localhost:8000', ws: true }
  }
}
```

- [ ] **Step 2: Set WebSocket URL in `useWebSocket`**

Default to `ws://localhost:8000/ws` (or relative `/ws` in dev via proxy).

- [ ] **Step 3: Tune backend broadcast**

In the WS endpoint, after each engine tick, serialize and send `WorldStateMsg` to all connected clients. Throttle to max ~20 msgs/sec regardless of tick speed (send latest state, skip intermediate if client is slow).

- [ ] **Step 4: Wire SimControls send**

Pause button sends `{ type: "command", protocol: 1, action: "pause" }`. Resume sends `action: "resume"`. Speed selector sends `{ action: "set_speed", value: <multiplier> }`.

- [ ] **Step 5: End-to-end smoke test**

Terminal 1: `cd backend && uvicorn genesis.main:app --reload`
Terminal 2: `cd frontend && npm run dev`

Verify:
- Connection indicator turns green
- Time display increments
- Pause/resume works
- Speed change works
- Kill backend → indicator turns red → restart backend → indicator turns green, time resumes

- [ ] **Step 6: Commit**

```bash
git add frontend/vite.config.ts frontend/src/ backend/genesis/main.py
git commit -m "feat: end-to-end WebSocket integration between frontend and backend"
```

---

### Task 7: Tests, CLAUDE.md & Final Verification

**Files:**
- Verify/fix: all files in `tests/`
- Create: `CLAUDE.md`
- Modify: `README.md` (final version)

**Interfaces:**
- Consumes: everything
- Produces: all tests green, both builds pass, documentation complete

- [ ] **Step 1: Run full backend test suite**

```bash
cd backend && python -m pytest ../tests/ -v
```

Fix any failures.

- [ ] **Step 2: Verify frontend builds cleanly**

```bash
cd frontend && npm run build
```

Fix any TypeScript errors.

- [ ] **Step 3: Run full end-to-end smoke test**

Start backend, start frontend, verify all 5 checks from Task 6 Step 5.

- [ ] **Step 4: Create `CLAUDE.md`**

Document: project structure, build/run/test commands, architecture (backend = source of truth, WS protocol, Three.js scene separation from Vue), key conventions.

- [ ] **Step 5: Update `README.md`**

Project description, prerequisites (Python 3.10+, Node 22+), setup and run commands for Windows, architecture overview, Phase 0 scope and limitations.

- [ ] **Step 6: Final commit**

```bash
git add CLAUDE.md README.md tests/
git commit -m "docs: add CLAUDE.md and finalize README, all tests passing"
```

---

## Execution Notes

- Tasks 1 → 2 → 3 are sequential (each builds on prior).
- Task 4 (Three.js scene) is independent of Tasks 2–3 and can run in parallel with them.
- Task 5 depends on Task 4 (imports SceneManager).
- Task 6 depends on Tasks 3 + 5.
- Task 7 depends on all.

Parallel opportunities: Task 4 can run alongside Tasks 2+3. That's the main parallelism win.
