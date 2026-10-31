import math

import numpy as np
import pytest

from genesis.modules.creatures.interactions import (
    FoodRequest,
    allocate_food,
    resolve_food_requests,
)
from genesis.modules.ecology import EcosystemSystem
from genesis.modules.geography import build_grid_geography, load_water_dataset
from genesis.simulation.config import SimulationConfig


@pytest.fixture
def ecosystem() -> EcosystemSystem:
    config = SimulationConfig()
    geography = build_grid_geography(load_water_dataset(config.resolved_world_data_path))
    return EcosystemSystem(seed=42, config=config, geography=geography)


def rich_cell(ecosystem: EcosystemSystem) -> int:
    return int(np.argmax(ecosystem.grid.resource_kg))


@pytest.mark.parametrize("flat_index", [-1, 1_600, True])
def test_resource_consumption_rejects_invalid_indices(ecosystem, flat_index):
    with pytest.raises((IndexError, ValueError)):
        ecosystem.grid.consume_resource(flat_index, 1)


@pytest.mark.parametrize("requested", [-1, math.nan, math.inf])
def test_resource_consumption_rejects_invalid_requests(ecosystem, requested):
    with pytest.raises(ValueError):
        ecosystem.grid.consume_resource(rich_cell(ecosystem), requested)


def test_resource_consumption_never_exceeds_available_or_breaks_derivation(ecosystem):
    grid = ecosystem.grid
    cell = rich_cell(ecosystem)
    available = float(grid.resource_kg.flat[cell])
    revision = grid.dynamic_revision

    consumed = grid.consume_resource(cell, available * 2)

    assert consumed == pytest.approx(available)
    assert grid.resource_kg.flat[cell] == 0
    assert grid.biomass_kg_m2.flat[cell] == 0
    assert np.all(grid.resource_kg >= 0)
    assert np.all(grid.biomass_kg_m2 >= 0)
    assert grid.dynamic_revision == revision + 1


def test_scarce_food_allocation_is_proportional_conservative_and_order_independent():
    requests = [
        FoodRequest("herbivore-0003", 10, 6),
        FoodRequest("herbivore-0001", 10, 2),
        FoodRequest("herbivore-0002", 10, 4),
    ]

    forward = allocate_food(requests, available_kg=3)
    reverse = allocate_food(reversed(requests), available_kg=3)

    assert forward == reverse == {
        "herbivore-0001": 0.5,
        "herbivore-0002": 1.0,
        "herbivore-0003": 1.5,
    }
    assert sum(forward.values()) == pytest.approx(3, abs=1e-12)


def test_grouped_consumption_mutates_each_cell_once_and_refreshes_statistics(ecosystem):
    grid = ecosystem.grid
    cells = [int(cell) for cell in np.flatnonzero(grid.resource_kg >= 10)[:2]]
    before_total = ecosystem.stats.total_biomass_kg
    before_revision = grid.dynamic_revision
    fractions = np.choose(grid.geography.biome_id, [0.0, 0.5, 0.6, 0.2])
    requests = [
        FoodRequest("herbivore-0002", cells[0], 2),
        FoodRequest("herbivore-0001", cells[0], 4),
        FoodRequest("herbivore-0003", cells[1], 1),
    ]

    allocations = resolve_food_requests(ecosystem, requests, tick_count=123)

    consumed_resource = sum(allocations.values())
    expected_biomass_loss = sum(
        allocations[request.creature_id] / float(fractions.flat[request.cell_index])
        for request in requests
    )
    assert consumed_resource == pytest.approx(7)
    assert ecosystem.stats.total_biomass_kg == pytest.approx(
        before_total - expected_biomass_loss,
    )
    assert grid.dynamic_revision == before_revision + 1
    assert ecosystem.stats.revision == grid.dynamic_revision
    assert ecosystem.stats.last_tick == 123
    assert np.all(grid.resource_kg >= 0)
    assert np.all(grid.biomass_kg_m2 >= 0)
    expected_resource = grid.biomass_kg_m2 * 25 * fractions
    assert np.array_equal(grid.resource_kg, expected_resource)


def test_consumption_refresh_matches_complete_grid_statistics(ecosystem):
    cell = rich_cell(ecosystem)
    ecosystem.grid.consume_resource(cell, 1)

    ecosystem.refresh_consumption_statistics(tick_count=321)

    assert ecosystem.stats == ecosystem.grid.statistics(day_index=0, last_tick=321)
