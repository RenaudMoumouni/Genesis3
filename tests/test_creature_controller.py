from dataclasses import FrozenInstanceError
import random
from types import SimpleNamespace

import pytest

from genesis.modules.creatures.controller import IntentKind, RuleBasedController
from genesis.modules.creatures.perception import build_observation
from genesis.modules.creatures.state import BehaviorState, CreatureState
from genesis.modules.ecology import EcosystemSystem
from genesis.modules.geography import build_grid_geography, load_water_dataset
from genesis.simulation.config import SimulationConfig


@pytest.fixture
def ecosystem() -> EcosystemSystem:
    config = SimulationConfig()
    geography = build_grid_geography(load_water_dataset(config.resolved_world_data_path))
    system = EcosystemSystem(seed=42, config=config, geography=geography)
    system.grid.resource_kg[:] = 0
    return system


def animal(ecosystem: EcosystemSystem, **changes) -> CreatureState:
    values = {
        "id": "herbivore-0001",
        "species_id": "roe-deer",
        "x_m": float(ecosystem.geography.x_centers[20]),
        "z_m": float(ecosystem.geography.z_centers[20]),
        "energy": 0.9,
        "hydration": 0.9,
        "stamina": 0.9,
    }
    values.update(changes)
    return CreatureState(**values)


def banks(*points: tuple[float, float]):
    return tuple(
        SimpleNamespace(water_body_id=f"water-{index}", x_m=x, z_m=z, cell_index=index)
        for index, (x, z) in enumerate(points)
    )


def test_food_perception_has_35_m_radius_stable_order_and_read_only_data(ecosystem):
    grid = ecosystem.grid
    grid.resource_kg[20, 21] = 4
    grid.resource_kg[21, 20] = 5
    grid.resource_kg[20, 27] = 6
    grid.resource_kg[20, 28] = 100

    observation = build_observation(animal(ecosystem), ecosystem, ())

    assert [(item.flat_index, item.resource_kg) for item in observation.food] == [
        (821, 4),
        (860, 5),
        (827, 6),
    ]
    assert [item.distance_m for item in observation.food] == [5, 5, 35]
    assert isinstance(observation.food, tuple)
    with pytest.raises(FrozenInstanceError):
        observation.energy = 0


def test_controller_prioritizes_hydration_then_energy(ecosystem):
    ecosystem.grid.resource_kg[20, 21] = 10
    bank_points = banks((12.5, 2.5))
    controller = RuleBasedController()

    thirsty = build_observation(
        animal(ecosystem, hydration=0.34, energy=0.2, stamina=0.1),
        ecosystem,
        bank_points,
    )
    hungry = build_observation(animal(ecosystem, energy=0.39, stamina=0.1), ecosystem, bank_points)

    water_intent = controller.decide(thirsty, random.Random(1))
    food_intent = controller.decide(hungry, random.Random(1))
    assert water_intent.kind is IntentKind.SEEK_WATER
    assert (water_intent.target_x_m, water_intent.target_z_m) == (12.5, 2.5)
    assert food_intent.kind is IntentKind.SEEK_FOOD
    assert food_intent.target_cell == 821


def test_controller_continues_drinking_eating_and_rest_until_upper_threshold(ecosystem):
    ecosystem.grid.resource_kg[20, 20] = 10
    position = (2.5, 2.5)
    controller = RuleBasedController()

    drinking = build_observation(
        animal(ecosystem, behavior=BehaviorState.SEEK_WATER, hydration=0.5),
        ecosystem,
        banks(position),
    )
    eating = build_observation(
        animal(
            ecosystem,
            behavior=BehaviorState.SEEK_FOOD,
            energy=0.5,
            target_kind="food",
            target_cell=820,
        ),
        ecosystem,
        (),
    )
    resting = build_observation(
        animal(ecosystem, behavior=BehaviorState.REST, stamina=0.70),
        ecosystem,
        (),
    )
    recovered = build_observation(
        animal(ecosystem, behavior=BehaviorState.REST, stamina=0.75),
        ecosystem,
        (),
    )

    assert controller.decide(drinking, random.Random(1)).kind is IntentKind.DRINK
    assert controller.decide(eating, random.Random(1)).kind is IntentKind.EAT
    assert controller.decide(resting, random.Random(1)).kind is IntentKind.REST
    assert controller.decide(recovered, random.Random(1)).kind is IntentKind.EXPLORE


def test_low_stamina_starts_rest_without_oscillating(ecosystem):
    controller = RuleBasedController()
    tired = build_observation(animal(ecosystem, stamina=0.24), ecosystem, ())
    boundary = build_observation(
        animal(ecosystem, behavior=BehaviorState.REST, stamina=0.25),
        ecosystem,
        (),
    )

    assert controller.decide(tired, random.Random(2)).kind is IntentKind.REST
    assert controller.decide(boundary, random.Random(2)).kind is IntentKind.REST


def test_exploration_is_deterministic_for_equal_rng_state(ecosystem):
    observation = build_observation(animal(ecosystem), ecosystem, ())

    first = RuleBasedController().decide(observation, random.Random(99))
    second = RuleBasedController().decide(observation, random.Random(99))

    assert first == second
    assert first.kind is IntentKind.EXPLORE
    assert first.target_cell is not None


def test_dead_creature_is_terminal(ecosystem):
    observation = build_observation(
        animal(ecosystem, alive=False, health=0, behavior=BehaviorState.DEAD),
        ecosystem,
        (),
    )

    intent = RuleBasedController().decide(observation, random.Random(3))

    assert intent.kind is IntentKind.IDLE
    assert intent.target_cell is None


def test_invalid_food_target_is_replaced_immediately(ecosystem):
    ecosystem.grid.resource_kg[20, 22] = 8
    observation = build_observation(
        animal(
            ecosystem,
            behavior=BehaviorState.SEEK_FOOD,
            energy=0.3,
            target_kind="food",
            target_cell=821,
        ),
        ecosystem,
        (),
    )

    assert not observation.target_valid
    intent = RuleBasedController().decide(observation, random.Random(4))
    assert intent.kind is IntentKind.SEEK_FOOD
    assert intent.target_cell == 822


def test_valid_travel_target_is_retained_until_arrival(ecosystem):
    exploring = build_observation(
        animal(
            ecosystem,
            behavior=BehaviorState.EXPLORE,
            target_kind="explore",
            target_cell=822,
            target_x_m=12.5,
            target_z_m=2.5,
        ),
        ecosystem,
        (),
    )

    intent = RuleBasedController().decide(exploring, random.Random(4))

    assert intent.kind is IntentKind.EXPLORE
    assert intent.target_cell == 822
    assert (intent.target_x_m, intent.target_z_m) == (12.5, 2.5)


def test_reached_exploration_target_is_replaced(ecosystem):
    reached = build_observation(
        animal(
            ecosystem,
            behavior=BehaviorState.EXPLORE,
            target_kind="explore",
            target_cell=820,
            target_x_m=2.5,
            target_z_m=2.5,
        ),
        ecosystem,
        (),
    )

    intent = RuleBasedController().decide(reached, random.Random(4))

    assert reached.at_target
    assert intent.kind is IntentKind.EXPLORE
    assert intent.target_cell != 820
