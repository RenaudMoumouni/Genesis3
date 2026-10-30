from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
import math


class BehaviorState(str, Enum):
    IDLE = "idle"
    EXPLORE = "explore"
    SEEK_FOOD = "seek_food"
    EAT = "eat"
    SEEK_WATER = "seek_water"
    DRINK = "drink"
    REST = "rest"
    DEAD = "dead"


class DeathCause(str, Enum):
    DEHYDRATION = "dehydration"
    STARVATION = "starvation"


@dataclass
class CreatureState:
    id: str
    species_id: str
    x_m: float = 0.0
    z_m: float = 0.0
    heading_rad: float = 0.0
    speed_m_s: float = 0.0
    behavior: BehaviorState = BehaviorState.IDLE
    energy: float = 1.0
    hydration: float = 1.0
    stamina: float = 1.0
    health: float = 1.0
    target_kind: str | None = None
    target_x_m: float | None = None
    target_z_m: float | None = None
    target_cell: int | None = None
    path: tuple[int, ...] = ()
    waypoint_index: int = 0
    route_validated: bool = False
    decision_accumulator_ticks: int = 0
    state_entry_tick: int = 0
    alive: bool = True
    death_tick: int | None = None
    death_cause: DeathCause | None = None
    consumed_food_kg: float = 0.0
    distance_traveled_m: float = 0.0
    successful_drinks: int = 0
    behavior_seconds: dict[str, float] = field(default_factory=dict)
    no_progress_seconds: float = 0.0
    stuck_reported: bool = False

    def __post_init__(self) -> None:
        if not self.id or not self.species_id:
            raise ValueError("Creature identity cannot be empty")
        for name in ("x_m", "z_m", "heading_rad", "speed_m_s"):
            if not math.isfinite(getattr(self, name)):
                raise ValueError(f"{name} must be finite")
        for name in ("energy", "hydration", "stamina", "health"):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be finite and between 0 and 1")

    @property
    def hunger(self) -> float:
        return 1 - self.energy

    @property
    def thirst(self) -> float:
        return 1 - self.hydration
