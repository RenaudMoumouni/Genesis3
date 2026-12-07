from __future__ import annotations

import copy

import pytest

from genesis.modules.creatures.state import BehaviorState
from genesis.simulation.world import WorldState
from tools.behavior_observer import BehaviorObserver


def _small_world(seed: int = 7) -> WorldState:
    return WorldState(seed=seed)


def test_observe_does_not_mutate_world_or_rng():
    world = _small_world()
    before = copy.deepcopy(world.to_dict())

    observer = BehaviorObserver(sample_ticks=100)
    observer.observe(world)
    observer.finish(world)

    assert world.to_dict() == before


def test_observer_counts_critical_episode_and_behavior_purpose():
    world = _small_world()
    creature = world.creatures.creatures["herbivore-0001"]
    observer = BehaviorObserver(sample_ticks=1)

    creature.energy = 0.39
    creature.behavior = BehaviorState.SEEK_FOOD
    creature.target_kind = "food"
    observer.observe(world)
    world.clock.tick()
    creature.energy = 0.20
    observer.observe(world)
    world.clock.tick()
    creature.energy = 0.50
    creature.behavior = BehaviorState.SEEK_WATER
    creature.target_kind = "water"
    observer.observe(world)

    individual = observer.finish(world).individuals[0]
    assert individual.critical_energy_episodes == 1
    assert individual.critical_energy_sampled_seconds == pytest.approx(7.2)
    assert individual.travel_food_sampled_seconds == pytest.approx(7.2)
    assert individual.travel_water_sampled_seconds == pytest.approx(3.6)


def test_observer_aggregates_cells_and_estimates_water_body_use():
    world = _small_world()
    creature = world.creatures.creatures["herbivore-0001"]
    bank = world.creatures.bank_points[0]
    creature.x_m = bank.x_m
    creature.z_m = bank.z_m
    creature.behavior = BehaviorState.DRINK
    observer = BehaviorObserver(sample_ticks=100)

    observer.observe(world)
    individual = observer.finish(world).individuals[0]

    assert sum(count for _, count in individual.spatial_samples) == 1
    assert individual.water_body_samples == ((bank.water_body_id, 1),)


def test_observer_result_order_is_stable_and_sample_ticks_are_validated():
    world = _small_world()
    observer = BehaviorObserver()
    observer.observe(world)

    first = observer.finish(world)
    second = observer.finish(world)

    assert first == second
    assert [item.creature_id for item in first.individuals] == sorted(
        world.creatures.creatures
    )
    for invalid in (0, -1, 1.5, True):
        with pytest.raises(ValueError):
            BehaviorObserver(sample_ticks=invalid)
