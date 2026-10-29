import numpy as np

from genesis.simulation.config import SimulationConfig


class SimulationClock:
    def __init__(
        self,
        seed: int,
        tick_rate: float | None = None,
        config: SimulationConfig | None = None,
    ):
        if config is not None and tick_rate is not None and tick_rate != config.tick_rate:
            raise ValueError("tick_rate conflicts with simulation config")
        if config is None:
            rate = 20 if tick_rate is None else tick_rate
            if isinstance(rate, bool) or not float(rate).is_integer():
                raise ValueError("tick_rate must be a positive integer")
            config = SimulationConfig(tick_rate=int(rate))
        self.seed = seed
        self.config = config
        self.tick_rate = config.tick_rate
        self.dt = float(config.simulated_seconds_per_tick)
        self.tick_count = 0
        self.rng = np.random.default_rng(seed)

    @property
    def time(self) -> float:
        return float(self.config.elapsed_seconds(self.tick_count))

    @property
    def day_index(self) -> int:
        return self.tick_count // self.config.ticks_per_day

    @property
    def day_fraction(self) -> float:
        return (self.tick_count % self.config.ticks_per_day) / self.config.ticks_per_day

    def tick(self, steps: int = 1) -> None:
        if isinstance(steps, bool) or not isinstance(steps, int) or steps < 0:
            raise ValueError("steps must be a non-negative integer")
        self.tick_count += steps

    def to_dict(self) -> dict:
        return {
            "seed": self.seed,
            "tick_rate": self.tick_rate,
            "tick_count": self.tick_count,
            "time": self.time,
            "rng_state": self.rng.bit_generator.state,
            "config": self.config.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SimulationClock":
        config_data = data.get("config")
        config = (
            SimulationConfig.from_dict(config_data)
            if config_data is not None
            else SimulationConfig(tick_rate=int(data["tick_rate"]))
        )
        clock = cls(seed=data["seed"], config=config)
        clock.tick_count = data["tick_count"]
        clock.rng.bit_generator.state = data["rng_state"]
        return clock
