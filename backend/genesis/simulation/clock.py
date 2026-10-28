import numpy as np


class SimulationClock:
    def __init__(self, seed: int, tick_rate: float = 20.0):
        self.seed = seed
        self.tick_rate = tick_rate
        self.dt = 1.0 / tick_rate
        self.tick_count = 0
        self.time = 0.0
        self.rng = np.random.default_rng(seed)

    def tick(self) -> None:
        self.tick_count += 1
        self.time = self.tick_count * self.dt

    def to_dict(self) -> dict:
        return {
            "seed": self.seed,
            "tick_rate": self.tick_rate,
            "tick_count": self.tick_count,
            "time": self.time,
            "rng_state": self.rng.bit_generator.state,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SimulationClock":
        clock = cls(seed=data["seed"], tick_rate=data["tick_rate"])
        clock.tick_count = data["tick_count"]
        clock.time = data["time"]
        clock.rng.bit_generator.state = data["rng_state"]
        return clock
