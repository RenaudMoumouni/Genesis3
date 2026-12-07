"""Read-only aggregates for deterministic creature behavior experiments."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import math

import numpy as np

from genesis.modules.creatures.state import BehaviorState
from genesis.simulation.world import WorldState


@dataclass(frozen=True)
class IndividualStudy:
    creature_id: str
    sample_count: int
    alive: bool
    death_tick: int | None
    death_cause: str | None
    energy_min: float
    energy_mean: float
    hydration_min: float
    hydration_mean: float
    stamina_min: float
    stamina_mean: float
    health_min: float
    health_mean: float
    critical_energy_episodes: int
    critical_hydration_episodes: int
    critical_stamina_episodes: int
    critical_energy_sampled_seconds: float
    critical_hydration_sampled_seconds: float
    critical_stamina_sampled_seconds: float
    travel_food_sampled_seconds: float
    travel_water_sampled_seconds: float
    exploration_sampled_seconds: float
    consumed_food_kg: float
    distance_traveled_m: float
    successful_drinks: int
    behavior_seconds: tuple[tuple[str, float], ...]
    spatial_samples: tuple[tuple[int, int], ...]
    water_body_samples: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class StudyResult:
    sample_ticks: int
    sample_seconds: float
    observation_count: int
    tick_count: int
    alive_count: int
    dead_count: int
    failed_plans: int
    stuck_detections: int
    total_biomass_kg: float
    accessible_resource_kg: float
    individuals: tuple[IndividualStudy, ...]


@dataclass
class _Accumulator:
    count: int = 0
    energy_sum: float = 0.0
    hydration_sum: float = 0.0
    stamina_sum: float = 0.0
    health_sum: float = 0.0
    energy_min: float = 1.0
    hydration_min: float = 1.0
    stamina_min: float = 1.0
    health_min: float = 1.0
    critical_energy_episodes: int = 0
    critical_hydration_episodes: int = 0
    critical_stamina_episodes: int = 0
    energy_critical: bool = False
    hydration_critical: bool = False
    stamina_critical: bool = False
    critical_energy_samples: int = 0
    critical_hydration_samples: int = 0
    critical_stamina_samples: int = 0
    travel_food_samples: int = 0
    travel_water_samples: int = 0
    exploration_samples: int = 0
    cells: Counter[int] = field(default_factory=Counter)
    water_bodies: Counter[str] = field(default_factory=Counter)


class BehaviorObserver:
    def __init__(self, sample_ticks: int = 100):
        if isinstance(sample_ticks, bool) or not isinstance(sample_ticks, int) or sample_ticks <= 0:
            raise ValueError("sample_ticks must be a positive integer")
        self.sample_ticks = sample_ticks
        self._samples = 0
        self._sample_seconds: float | None = None
        self._individuals: dict[str, _Accumulator] = {}

    def observe(self, world: WorldState) -> None:
        sample_seconds = float(world.config.simulated_seconds_per_tick) * self.sample_ticks
        if self._sample_seconds is None:
            self._sample_seconds = sample_seconds
        elif self._sample_seconds != sample_seconds:
            raise ValueError("world cadence changed during observation")

        geography = world.ecosystem.geography
        for creature_id in sorted(world.creatures.creatures):
            creature = world.creatures.creatures[creature_id]
            item = self._individuals.setdefault(creature_id, _Accumulator())
            item.count += 1
            item.energy_sum += creature.energy
            item.hydration_sum += creature.hydration
            item.stamina_sum += creature.stamina
            item.health_sum += creature.health
            item.energy_min = min(item.energy_min, creature.energy)
            item.hydration_min = min(item.hydration_min, creature.hydration)
            item.stamina_min = min(item.stamina_min, creature.stamina)
            item.health_min = min(item.health_min, creature.health)
            item.energy_critical = self._record_threshold(
                creature.energy < 0.40,
                item.energy_critical,
                item,
                "energy",
            )
            item.hydration_critical = self._record_threshold(
                creature.hydration < 0.35,
                item.hydration_critical,
                item,
                "hydration",
            )
            item.stamina_critical = self._record_threshold(
                creature.stamina < 0.25,
                item.stamina_critical,
                item,
                "stamina",
            )
            if creature.behavior is BehaviorState.SEEK_FOOD:
                item.travel_food_samples += 1
            elif creature.behavior is BehaviorState.SEEK_WATER:
                item.travel_water_samples += 1
            elif creature.behavior is BehaviorState.EXPLORE:
                item.exploration_samples += 1

            cell = geography.cell_for(creature.x_m, creature.z_m)
            if cell is not None:
                item.cells[geography.flat_index(*cell)] += 1
            if creature.behavior is BehaviorState.DRINK:
                nearest = min(
                    world.creatures.bank_points,
                    key=lambda point: (
                        math.hypot(point.x_m - creature.x_m, point.z_m - creature.z_m),
                        point.water_body_id,
                        point.cell_index,
                    ),
                    default=None,
                )
                if nearest is not None and math.hypot(
                    nearest.x_m - creature.x_m,
                    nearest.z_m - creature.z_m,
                ) <= 1:
                    item.water_bodies[nearest.water_body_id] += 1
        self._samples += 1

    def finish(self, world: WorldState) -> StudyResult:
        if self._sample_seconds is None or not self._samples:
            raise ValueError("at least one observation is required")
        individuals = []
        for creature_id in sorted(world.creatures.creatures):
            creature = world.creatures.creatures[creature_id]
            item = self._individuals[creature_id]
            individuals.append(IndividualStudy(
                creature_id=creature_id,
                sample_count=item.count,
                alive=creature.alive,
                death_tick=creature.death_tick,
                death_cause=creature.death_cause.value if creature.death_cause else None,
                energy_min=item.energy_min,
                energy_mean=item.energy_sum / item.count,
                hydration_min=item.hydration_min,
                hydration_mean=item.hydration_sum / item.count,
                stamina_min=item.stamina_min,
                stamina_mean=item.stamina_sum / item.count,
                health_min=item.health_min,
                health_mean=item.health_sum / item.count,
                critical_energy_episodes=item.critical_energy_episodes,
                critical_hydration_episodes=item.critical_hydration_episodes,
                critical_stamina_episodes=item.critical_stamina_episodes,
                critical_energy_sampled_seconds=item.critical_energy_samples * self._sample_seconds,
                critical_hydration_sampled_seconds=(
                    item.critical_hydration_samples * self._sample_seconds
                ),
                critical_stamina_sampled_seconds=(
                    item.critical_stamina_samples * self._sample_seconds
                ),
                travel_food_sampled_seconds=item.travel_food_samples * self._sample_seconds,
                travel_water_sampled_seconds=item.travel_water_samples * self._sample_seconds,
                exploration_sampled_seconds=item.exploration_samples * self._sample_seconds,
                consumed_food_kg=creature.consumed_food_kg,
                distance_traveled_m=creature.distance_traveled_m,
                successful_drinks=creature.successful_drinks,
                behavior_seconds=tuple(sorted(creature.behavior_seconds.items())),
                spatial_samples=tuple(sorted(item.cells.items())),
                water_body_samples=tuple(sorted(item.water_bodies.items())),
            ))
        stats = world.creatures.stats
        return StudyResult(
            sample_ticks=self.sample_ticks,
            sample_seconds=self._sample_seconds,
            observation_count=self._samples,
            tick_count=world.tick_count,
            alive_count=stats.alive_count,
            dead_count=stats.dead_count,
            failed_plans=stats.failed_plans,
            stuck_detections=stats.stuck_detections,
            total_biomass_kg=world.ecosystem.stats.total_biomass_kg,
            accessible_resource_kg=float(np.sum(world.ecosystem.grid.resource_kg)),
            individuals=tuple(individuals),
        )

    @staticmethod
    def _record_threshold(
        current: bool,
        previous: bool,
        item: _Accumulator,
        name: str,
    ) -> bool:
        if current and not previous:
            setattr(item, f"critical_{name}_episodes", getattr(item, f"critical_{name}_episodes") + 1)
        if current:
            setattr(item, f"critical_{name}_samples", getattr(item, f"critical_{name}_samples") + 1)
        return current
