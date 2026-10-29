import asyncio
import json
import logging
import math
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from genesis.simulation.engine import SimulationEngine
from genesis.protocol.messages import (
    WorldStateMsg, parse_client_message, ErrorMsg, PROTOCOL_VERSION,
)

logger = logging.getLogger("genesis")

engine: SimulationEngine | None = None
_clients: set[WebSocket] = set()
_broadcast_task: asyncio.Task | None = None

DEFAULT_SEED = 42
BROADCAST_INTERVAL = 1.0 / 20  # 20 Hz max


class EcosystemBroadcastGate:
    def __init__(self):
        self.last_revision = -1
        self.last_sent_at = -math.inf

    def include_dynamic(self, revision: int, now: float) -> bool:
        if revision == self.last_revision or now - self.last_sent_at < 1.0:
            return False
        self.last_revision = revision
        self.last_sent_at = now
        return True


_ecosystem_gate = EcosystemBroadcastGate()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global engine, _broadcast_task, _ecosystem_gate
    engine = SimulationEngine(seed=DEFAULT_SEED)
    _ecosystem_gate = EcosystemBroadcastGate()
    engine.start()
    _broadcast_task = asyncio.create_task(_broadcast_loop())
    yield
    if _broadcast_task:
        _broadcast_task.cancel()
        try:
            await _broadcast_task
        except asyncio.CancelledError:
            pass
    if engine:
        engine.stop()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def health():
    return {"name": "Genesis 3", "version": "0.1.0", "protocol": PROTOCOL_VERSION}


async def _broadcast_loop():
    while True:
        if _clients and engine:
            compact = engine.get_network_state()
            revision = compact["modules"]["ecosystem"]["revision"]
            include_dynamic = _ecosystem_gate.include_dynamic(revision, time.monotonic())
            state = (
                engine.get_network_state(include_dynamic=True)
                if include_dynamic
                else compact
            )
            msg = WorldStateMsg(
                clock=state["clock"],
                modules=state.get("modules", {}),
                speed=state["speed"],
                paused=state["paused"],
            )
            data = msg.model_dump_json()
            stale = []
            for ws in _clients.copy():
                try:
                    await ws.send_text(data)
                except Exception:
                    stale.append(ws)
            for ws in stale:
                _clients.discard(ws)
        await asyncio.sleep(BROADCAST_INTERVAL)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _clients.add(ws)
    try:
        if engine:
            state = engine.get_network_state(include_static=True, include_dynamic=True)
            init_msg = WorldStateMsg(
                clock=state["clock"],
                modules=state.get("modules", {}),
                speed=state["speed"],
                paused=state["paused"],
            )
            await ws.send_text(init_msg.model_dump_json())

        while True:
            raw = await ws.receive_text()
            try:
                data = json.loads(raw)
                cmd = parse_client_message(data)
                if engine:
                    if cmd.action == "set_speed":
                        engine.enqueue(cmd.action, cmd.value)
                    else:
                        engine.enqueue(cmd.action)
            except (json.JSONDecodeError, ValueError) as exc:
                err = ErrorMsg(message=str(exc))
                await ws.send_text(err.model_dump_json())
    except WebSocketDisconnect:
        pass
    finally:
        _clients.discard(ws)
