from __future__ import annotations

import copy
from dataclasses import asdict, dataclass
import math

import numpy as np
import pytest

from genesis.simulation.world import WorldState


TICKS_PER_DAY = 24_000
pytestmark = pytest.mark.longrun


@dataclass(frozen=True)
class DailyCreatureMetrics:
    day: int
    alive: int
    mean_energy: float
    mean_hydration: float
    mean_stamina: float
    total_food_kg: float
    total_distance_m: float
    successful_drinks: int
    failed_plans: int
    stuck_detections: int
    behavior_seconds: dict[str, float]
    ecosystem_resource_kg: float


def simulate_days(world: WorldState, days: int) -> list[DailyCreatureMetrics]:
    metrics = []
    start_day = world.tick_count // TICKS_PER_DAY
    for offset in range(1, days + 1):
        world.run_ticks(TICKS_PER_DAY)
        _assert_creatures_bounded_and_on_land(world)
        creatures = list(world.creatures.creatures.values())
        stats = world.creatures.stats
        metrics.append(DailyCreatureMetrics(
            day=start_day + offset,
            alive=stats.alive_count,
            mean_energy=float(np.mean([creature.energy for creature in creatures])),
            mean_hydration=float(np.mean([creature.hydration for creature in creatures])),
            mean_stamina=float(np.mean([creature.stamina for creature in creatures])),
            total_food_kg=stats.total_food_kg,
            total_distance_m=stats.total_distance_m,
            successful_drinks=stats.successful_drinks,
            failed_plans=stats.failed_plans,
            stuck_detections=stats.stuck_detections,
            behavior_seconds=dict(stats.behavior_seconds),
            ecosystem_resource_kg=float(np.sum(world.ecosystem.grid.resource_kg)),
        ))
    return metrics


@pytest.mark.parametrize("seed", [1, 7, 42])
def test_favorable_seven_day_runs_survive_and_use_all_core_behaviors(seed):
    world = WorldState(seed=seed)

    daily = simulate_days(world, 7)
    final = daily[-1]
    behavior = final.behavior_seconds

    assert final.alive == 10
    assert final.stuck_detections == 0
    assert final.total_food_kg > 0
    assert final.total_distance_m > 0
    assert final.successful_drinks > 0
    for name in ("exploration", "travel", "eating", "drinking", "resting"):
        assert behavior.get(name, 0) > 0
    assert sum(behavior.values()) == pytest.approx(7 * 86_400 * 10, rel=1e-9)
    assert max(item.mean_hydration for item in daily) > min(item.mean_hydration for item in daily)
    assert max(item.mean_energy for item in daily) > min(item.mean_energy for item in daily)


def test_thirty_day_run_is_deterministic_and_seed_sensitive():
    first = WorldState(seed=7)
    second = WorldState(seed=7)

    first_daily = simulate_days(first, 30)
    second_daily = simulate_days(second, 30)

    assert first.to_dict() == second.to_dict()
    assert [asdict(item) for item in first_daily] == [asdict(item) for item in second_daily]
    different = WorldState(seed=8)
    simulate_days(different, 7)
    assert [
        (creature.x_m, creature.z_m)
        for creature in first.creatures.creatures.values()
    ] != [
        (creature.x_m, creature.z_m)
        for creature in different.creatures.creatures.values()
    ]


def test_ninety_day_save_split_restores_exactly():
    uninterrupted = WorldState(seed=11)
    uninterrupted.run_ticks(90 * TICKS_PER_DAY)

    split = WorldState(seed=11)
    split.run_ticks(45 * TICKS_PER_DAY)
    restored = WorldState.from_dict(copy.deepcopy(split.to_dict()))
    restored.run_ticks(45 * TICKS_PER_DAY)

    assert restored.to_dict() == uninterrupted.to_dict()
    _assert_creatures_bounded_and_on_land(restored)


def test_no_food_or_water_ends_in_deterministic_death():
    first = WorldState(seed=13)
    second = WorldState(seed=13)
    for world in (first, second):
        world.ecosystem.grid.biomass_kg_m2.fill(0)
        world.ecosystem.grid.resource_kg.fill(0)
        world.creatures.bank_points = ()
        simulate_days(world, 4)

    assert first.to_dict() == second.to_dict()
    assert first.creatures.stats.alive_count == 0
    assert all(
        creature.death_cause is not None
        for creature in first.creatures.creatures.values()
    )


def _assert_creatures_bounded_and_on_land(world: WorldState) -> None:
    bounds = world.creatures.geography.bounds
    for creature in world.creatures.creatures.values():
        values = (
            creature.x_m, creature.z_m, creature.energy, creature.hydration,
            creature.stamina, creature.health, creature.consumed_food_kg,
            creature.distance_traveled_m,
        )
        assert all(math.isfinite(value) for value in values)
        assert bounds.min_x <= creature.x_m <= bounds.max_x
        assert bounds.min_z <= creature.z_m <= bounds.max_z
        assert 0 <= creature.energy <= 1
        assert 0 <= creature.hydration <= 1
        assert 0 <= creature.stamina <= 1
        assert 0 <= creature.health <= 1
        if creature.alive:
            assert world.creatures.navigator.segment_is_walkable(
                (creature.x_m, creature.z_m),
                (creature.x_m, creature.z_m),
            )
