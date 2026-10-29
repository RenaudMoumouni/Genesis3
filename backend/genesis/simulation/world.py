from genesis.simulation.clock import SimulationClock
from genesis.simulation.config import SimulationConfig


class WorldState:
    def __init__(
        self,
        seed: int,
        tick_rate: float | None = None,
        config: SimulationConfig | None = None,
    ):
        self.seed = seed
        self.clock = SimulationClock(seed=seed, tick_rate=tick_rate, config=config)
        self.modules: dict = {}

    @property
    def config(self) -> SimulationConfig:
        return self.clock.config

    @property
    def tick_count(self) -> int:
        return self.clock.tick_count

    @property
    def time(self) -> float:
        return self.clock.time

    def tick(self) -> None:
        self.clock.tick()

    def run_ticks(self, ticks: int) -> None:
        if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks < 0:
            raise ValueError("ticks must be a non-negative integer")
        for _ in range(ticks):
            self.tick()

    def to_dict(self) -> dict:
        return {
            "seed": self.seed,
            "clock": self.clock.to_dict(),
            "modules": dict(self.modules),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WorldState":
        world = cls.__new__(cls)
        world.seed = data["seed"]
        world.clock = SimulationClock.from_dict(data["clock"])
        world.modules = dict(data.get("modules", {}))
        return world
