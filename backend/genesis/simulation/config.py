from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SimulationConfig:
    tick_rate: int = 20
    real_seconds_per_day: int = 1200
    weather_step_ticks: int = 20
    weather_regime_ticks: int = 500
    soil_step_ticks: int = 100
    vegetation_step_ticks: int = 1000
    creature_population: int = 10
    creature_decision_ticks: int = 100
    world_data_path: Path | None = None

    def __post_init__(self) -> None:
        for name in (
            "tick_rate",
            "real_seconds_per_day",
            "weather_step_ticks",
            "weather_regime_ticks",
            "soil_step_ticks",
            "vegetation_step_ticks",
            "creature_population",
            "creature_decision_ticks",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer")
        if self.world_data_path is not None and not isinstance(self.world_data_path, Path):
            object.__setattr__(self, "world_data_path", Path(self.world_data_path))

    @property
    def ticks_per_day(self) -> int:
        return self.tick_rate * self.real_seconds_per_day

    @property
    def simulated_seconds_per_tick(self) -> Fraction:
        return Fraction(86_400, self.ticks_per_day)

    @property
    def resolved_world_data_path(self) -> Path:
        if self.world_data_path is not None:
            return self.world_data_path.resolve()
        return Path(__file__).resolve().parents[3] / "shared" / "world" / "water-bodies.json"

    def elapsed_seconds(self, ticks: int) -> Fraction:
        if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks < 0:
            raise ValueError("ticks must be a non-negative integer")
        return self.simulated_seconds_per_tick * ticks

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["world_data_path"] = str(self.world_data_path) if self.world_data_path else None
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SimulationConfig":
        values = dict(data)
        if values.get("world_data_path") is not None:
            values["world_data_path"] = Path(values["world_data_path"])
        return cls(**values)
