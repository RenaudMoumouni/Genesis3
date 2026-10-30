import math
import threading
import time
from queue import Queue, Empty
from typing import Any

from genesis.simulation.config import SimulationConfig
from genesis.simulation.world import WorldState


class SimulationEngine:
    def __init__(
        self,
        seed: int,
        tick_rate: float | None = None,
        config: SimulationConfig | None = None,
    ):
        self.world = WorldState(seed=seed, tick_rate=tick_rate, config=config)
        self.tick_rate = self.world.config.tick_rate
        self._speed = 1.0
        self._paused = False
        self._running = False
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._command_queue: Queue[tuple[str, Any]] = Queue()
        self._stop_event = threading.Event()

    @property
    def speed(self) -> float:
        return self._speed

    @property
    def paused(self) -> bool:
        return self._paused

    @property
    def running(self) -> bool:
        return self._running

    def enqueue(self, action: str, value: Any = None) -> None:
        self._command_queue.put((action, value))
        if not self._running:
            self._process_commands()

    def _process_commands(self) -> None:
        while True:
            try:
                action, value = self._command_queue.get_nowait()
            except Empty:
                break
            if action == "pause":
                self._paused = True
            elif action == "resume":
                self._paused = False
            elif action == "set_speed":
                self._speed = max(0.1, float(value))

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if not self._running:
            return
        self._running = False
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._thread = None

    def _run_loop(self) -> None:
        deadline = time.monotonic()
        while not self._stop_event.is_set():
            self._process_commands()
            if self._paused:
                self._stop_event.wait(timeout=0.01)
                deadline = time.monotonic()
                continue
            interval = 1.0 / (self.tick_rate * self._speed)
            now = time.monotonic()
            due = _ticks_due(now, deadline, interval)
            if due == 0:
                self._stop_event.wait(timeout=deadline - now)
                continue
            with self._lock:
                if not self._paused:
                    self.world.run_ticks(due)
            deadline += due * interval

    def get_state(self) -> dict:
        with self._lock:
            state = self._state_unlocked()
        return state

    def get_network_state(
        self,
        include_static: bool = False,
        include_dynamic: bool = False,
        include_creature_static: bool = False,
        include_creature_poses: bool = False,
        include_creature_status: bool = False,
    ) -> dict:
        with self._lock:
            clock = self.world.clock.to_dict()
            modules = dict(self.world.modules)
            modules["ecosystem"] = self.world.ecosystem.to_public_snapshot(
                include_static=include_static,
                include_dynamic=include_dynamic,
            )
            modules["creatures"] = self.world.creatures.to_public_snapshot(
                tick_count=self.world.tick_count,
                include_static=include_creature_static,
                include_poses=include_creature_poses,
                include_status=include_creature_status,
            )
            return {
                "seed": self.world.seed,
                "clock": clock,
                "modules": modules,
                "speed": self._speed,
                "paused": self._paused,
            }

    def _state_unlocked(self) -> dict:
        state = self.world.to_dict()
        state["speed"] = self._speed
        state["paused"] = self._paused
        return state

    def run_headless(self, ticks: int) -> dict:
        if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks < 0:
            raise ValueError("ticks must be a non-negative integer")
        if self._running:
            raise RuntimeError("headless execution requires a stopped engine")
        self._process_commands()
        with self._lock:
            self.world.run_ticks(ticks)
            return self._state_unlocked()

    def load_state(self, data: dict) -> None:
        replacement = WorldState.from_dict(data)
        speed = float(data.get("speed", 1.0))
        paused = data.get("paused", False)
        if not math.isfinite(speed) or speed <= 0:
            raise ValueError("speed must be finite and positive")
        if not isinstance(paused, bool):
            raise ValueError("paused must be a boolean")
        with self._lock:
            self.world = replacement
            self.tick_rate = self.world.config.tick_rate
            self._speed = speed
            self._paused = paused


def _ticks_due(now: float, deadline: float, interval: float) -> int:
    if now < deadline:
        return 0
    return int((now - deadline) // interval) + 1
