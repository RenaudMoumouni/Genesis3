from fractions import Fraction
import random

import numpy as np
import pytest

from genesis.modules.creatures.controller import CreatureIntent, IntentKind
from genesis.modules.creatures.state import BehaviorState
from genesis.modules.creatures.system import CreatureSystem
from genesis.modules.ecology import EcosystemSystem
from genesis.modules.geography import build_grid_geography, load_water_dataset
from genesis.simulation.config import SimulationConfig


def context(seed=42, population=1, controller=None):
    config = SimulationConfig(creature_population=population)
    water = load_water_dataset(config.resolved_world_data_path)
    geography = build_grid_geography(water)
    ecosystem = EcosystemSystem(seed=seed, config=config, geography=geography)
    system = CreatureSystem(seed, config, geography, water, controller, ecosystem)
    return config, ecosystem, system


def test_spawn_has_stable_ids_dry_resource_capable_positions_and_independent_rng():
    config = SimulationConfig()
    water = load_water_dataset(config.resolved_world_data_path)
    geography = build_grid_geography(water)
    ecosystem = EcosystemSystem(seed=7, config=config, geography=geography)
    before = ecosystem.to_dict()

    first = CreatureSystem(7, config, geography, water, ecosystem=ecosystem)
    second = CreatureSystem(7, config, geography, water, ecosystem=ecosystem)

    assert ecosystem.to_dict() == before
    assert list(first.creatures) == [f"herbivore-{index:04d}" for index in range(1, 11)]
    assert [(item.x_m, item.z_m) for item in first.creatures.values()] == [
        (item.x_m, item.z_m) for item in second.creatures.values()
    ]
    for creature in first.creatures.values():
        cell = geography.cell_for(creature.x_m, creature.z_m)
        assert cell is not None
        assert ecosystem.grid.resource_kg[cell] >= 10
        assert first.navigator.segment_is_walkable(
            (creature.x_m, creature.z_m),
            (creature.x_m, creature.z_m),
        )
    expected = random.Random(7 ^ 0xC0FFEE).getstate()
    assert first.initial_rng_state == expected


class CountingController:
    def __init__(self, intent=CreatureIntent(IntentKind.IDLE)):
        self.calls = 0
        self.intent = intent

    def decide(self, observation, rng):
        self.calls += 1
        return self.intent


def test_decision_cadence_and_target_invalidation_are_immediate():
    controller = CountingController()
    config, ecosystem, system = context(controller=controller)
    elapsed = config.simulated_seconds_per_tick

    system.advance(elapsed, 1, ecosystem)
    for tick in range(2, 101):
        system.advance(elapsed, tick, ecosystem)
    assert controller.calls == 1

    creature = next(iter(system.creatures.values()))
    creature.target_kind = "food"
    creature.target_cell = 0
    system.advance(elapsed, 101, ecosystem)
    assert controller.calls == 2


def test_full_perception_runs_only_for_decisions_or_invalid_targets(monkeypatch):
    controller = CountingController()
    config, ecosystem, system = context(controller=controller)
    from genesis.modules.creatures import system as system_module

    original = system_module.build_observation
    calls = 0

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(system_module, "build_observation", counted)
    for tick in range(1, 101):
        system.advance(config.simulated_seconds_per_tick, tick, ecosystem)

    assert calls == 1


def test_valid_unchanged_intent_keeps_in_progress_route(monkeypatch):
    controller = CountingController(
        CreatureIntent(IntentKind.EXPLORE, 1599, 97.5, 97.5),
    )
    config, ecosystem, system = context(controller=controller)
    animal = next(iter(system.creatures.values()))
    animal.x_m = 2.5
    animal.z_m = 2.5
    system.advance(config.simulated_seconds_per_tick, 1, ecosystem)
    assert animal.path
    original_path = animal.path
    plan_calls = 0
    original_plan = system.navigator.plan

    def counted(*args, **kwargs):
        nonlocal plan_calls
        plan_calls += 1
        return original_plan(*args, **kwargs)

    monkeypatch.setattr(system.navigator, "plan", counted)
    for tick in range(2, 102):
        system.advance(config.simulated_seconds_per_tick, tick, ecosystem)

    assert plan_calls == 0
    assert animal.path == original_path


def test_real_controller_explores_seeks_eats_drinks_and_rests():
    config, ecosystem, exploring = context(seed=3)
    animal = next(iter(exploring.creatures.values()))
    exploring.advance(config.simulated_seconds_per_tick, 1, ecosystem)
    assert animal.behavior is BehaviorState.EXPLORE
    assert animal.distance_traveled_m > 0

    config, ecosystem, thirsty = context(seed=3)
    animal = next(iter(thirsty.creatures.values()))
    animal.hydration = 0.34
    thirsty.advance(config.simulated_seconds_per_tick, 1, ecosystem)
    assert animal.behavior is BehaviorState.SEEK_WATER

    point = thirsty.bank_points[0]
    animal.x_m, animal.z_m = point.x_m, point.z_m
    animal.target_kind = "water"
    animal.target_x_m, animal.target_z_m = point.x_m, point.z_m
    animal.decision_accumulator_ticks = config.creature_decision_ticks
    animal.hydration = 0.5
    thirsty.advance(Fraction(3_600), 2, ecosystem)
    assert animal.behavior is BehaviorState.DRINK
    assert animal.hydration > 0.5
    assert animal.successful_drinks == 1

    config, ecosystem, hungry = context(seed=3)
    animal = next(iter(hungry.creatures.values()))
    cell = int(np.argmax(ecosystem.grid.resource_kg))
    row, column = divmod(cell, ecosystem.geography.shape[1])
    animal.x_m = float(ecosystem.geography.x_centers[column])
    animal.z_m = float(ecosystem.geography.z_centers[row])
    animal.energy = 0.3
    animal.behavior = BehaviorState.SEEK_FOOD
    animal.target_kind = "food"
    animal.target_cell = cell
    before = float(ecosystem.grid.resource_kg.flat[cell])
    hungry.advance(Fraction(3_600), 1, ecosystem)
    assert animal.behavior is BehaviorState.EAT
    assert animal.consumed_food_kg == pytest.approx(0.4)
    assert ecosystem.grid.resource_kg.flat[cell] == pytest.approx(before - 0.4)

    config, ecosystem, resting = context(seed=3)
    animal = next(iter(resting.creatures.values()))
    animal.stamina = 0.2
    resting.advance(config.simulated_seconds_per_tick, 1, ecosystem)
    assert animal.behavior is BehaviorState.REST


def test_telemetry_is_exclusive_and_tracks_distance_intake_and_death():
    config, ecosystem, system = context(seed=9)
    animal = next(iter(system.creatures.values()))
    system.advance(config.simulated_seconds_per_tick, 1, ecosystem)
    assert sum(animal.behavior_seconds.values()) == pytest.approx(
        float(config.simulated_seconds_per_tick),
    )
    assert animal.distance_traveled_m > 0

    animal.energy = 0
    animal.hydration = 0
    animal.health = 0.01
    system.advance(Fraction(3_600), 2, ecosystem)
    assert not animal.alive
    assert animal.death_tick == 2
    assert system.stats.dead_count == 1


def test_stuck_detection_is_a_metric_not_a_behavior():
    controller = CountingController(CreatureIntent(IntentKind.SEEK_FOOD, 820, 2.5, 2.5))
    _, ecosystem, system = context(seed=5, controller=controller)
    animal = next(iter(system.creatures.values()))
    animal.x_m = 2.5
    animal.z_m = 2.5

    system.advance(Fraction(21_601), 1, ecosystem)

    assert animal.behavior is BehaviorState.SEEK_FOOD
    assert system.stats.stuck_detections == 1
    assert "stuck" not in {state.value for state in BehaviorState}


def test_revisions_change_only_when_authoritative_content_changes():
    controller = CountingController()
    _, ecosystem, system = context(seed=6, controller=controller)

    system.advance(Fraction(3_600), 1, ecosystem)
    revisions = system.revision, system.pose_revision, system.status_revision
    system.advance(Fraction(0), 2, ecosystem)

    assert (system.revision, system.pose_revision, system.status_revision) == revisions
