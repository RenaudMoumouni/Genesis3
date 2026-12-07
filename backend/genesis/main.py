import asyncio
import json
import logging
import math
import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from genesis.simulation.engine import SimulationEngine
from genesis.simulation.config import SimulationConfig
from genesis.protocol.messages import (
    WorldStateMsg, parse_client_message, ErrorMsg, PROTOCOL_VERSION,
)

logger = logging.getLogger("genesis")

engine: SimulationEngine | None = None
_clients: set[WebSocket] = set()
_broadcast_task: asyncio.Task | None = None

DEFAULT_SEED = 42
BROADCAST_INTERVAL = 1.0 / 20  # 20 Hz max
CLIENT_SEND_TIMEOUT = 0.5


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


class CreatureBroadcastGate:
    def __init__(self):
        self.last_pose_revision = -1
        self.last_pose_sent_at = -math.inf
        self.last_status_revision = -1
        self.last_status_sent_at = -math.inf

    def sections(
        self,
        pose_revision: int,
        status_revision: int,
        now: float,
    ) -> tuple[bool, bool]:
        include_poses = (
            pose_revision != self.last_pose_revision
            and now - self.last_pose_sent_at >= 0.1
        )
        include_status = (
            status_revision != self.last_status_revision
            and now - self.last_status_sent_at >= 1.0
        )
        if include_poses:
            self.last_pose_revision = pose_revision
            self.last_pose_sent_at = now
        if include_status:
            self.last_status_revision = status_revision
            self.last_status_sent_at = now
        return include_poses, include_status


_creature_gate = CreatureBroadcastGate()


def _log_background_failure(task: asyncio.Task) -> None:
    if task.cancelled():
        return
    error = task.exception()
    if error is not None:
        logger.error(
            "broadcast loop stopped",
            exc_info=(type(error), error, error.__traceback__),
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    global engine, _broadcast_task, _ecosystem_gate, _creature_gate
    config = SimulationConfig.for_world_profile(int(os.environ.get("GENESIS_WORLD_SIZE_M", "200")))
    engine = SimulationEngine(seed=DEFAULT_SEED, config=config)
    _ecosystem_gate = EcosystemBroadcastGate()
    _creature_gate = CreatureBroadcastGate()
    engine.start()
    _broadcast_task = asyncio.create_task(_broadcast_loop())
    _broadcast_task.add_done_callback(_log_background_failure)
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
            creatures = compact["modules"]["creatures"]
            now = time.monotonic()
            include_dynamic = _ecosystem_gate.include_dynamic(revision, now)
            include_poses, include_status = _creature_gate.sections(
                creatures["poseRevision"],
                creatures["statusRevision"],
                now,
            )
            state = engine.get_network_state(
                include_dynamic=include_dynamic,
                include_creature_poses=include_poses,
                include_creature_status=include_status,
            ) if include_dynamic or include_poses or include_status else compact
            msg = WorldStateMsg(
                clock=state["clock"],
                modules=state.get("modules", {}),
                speed=state["speed"],
                paused=state["paused"],
            )
            data = msg.model_dump_json()
            stale = []
            for ws in _clients.copy():
                if not await _send_with_timeout(ws, data):
                    stale.append(ws)
                    await _close_stale_client(ws)
            for ws in stale:
                _clients.discard(ws)
        await asyncio.sleep(BROADCAST_INTERVAL)


async def _send_with_timeout(ws: WebSocket, data: str, timeout: float = CLIENT_SEND_TIMEOUT) -> bool:
    try:
        await asyncio.wait_for(ws.send_text(data), timeout=timeout)
        return True
    except Exception:
        return False


async def _close_stale_client(ws: WebSocket) -> None:
    try:
        await asyncio.wait_for(ws.close(), timeout=CLIENT_SEND_TIMEOUT)
    except Exception:
        pass


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    _clients.add(ws)
    try:
        if engine:
            state = engine.get_network_state(
                include_static=True,
                include_dynamic=True,
                include_creature_static=True,
                include_creature_poses=True,
                include_creature_status=True,
            )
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
