import numpy as np
import pytest

from genesis.modules.ecology import EcologyGrid
from genesis.modules.geography import (
    AQUATIC,
    MEADOW,
    RIPARIAN,
    WOODLAND,
    build_grid_geography,
    load_water_dataset,
)
from genesis.simulation.config import SimulationConfig


@pytest.fixture(scope="module")
def geography():
    config = SimulationConfig()
    return build_grid_geography(load_water_dataset(config.resolved_world_data_path))


def test_ecology_grid_initializes_finite_bounded_authoritative_arrays(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)

    for field in (
        grid.soil_moisture,
        grid.fertility,
        grid.biomass_kg_m2,
        grid.plant_condition,
        grid.resource_kg,
    ):
        assert field.shape == (40, 40)
        assert field.dtype == np.float64
        assert np.isfinite(field).all()

    assert np.all((grid.soil_moisture >= 0) & (grid.soil_moisture <= 1))
    assert np.all((grid.fertility >= 0) & (grid.fertility <= 1))
    assert np.all((grid.plant_condition >= 0) & (grid.plant_condition <= 1))
    assert np.all(grid.biomass_kg_m2 >= 0)
    assert np.all(grid.resource_kg >= 0)
    assert grid.static_revision == 1
    assert grid.dynamic_revision == 0


def test_aquatic_cells_are_saturated_without_terrestrial_resources(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    aquatic = geography.is_submerged

    assert np.all(grid.soil_moisture[aquatic] == 1)
    assert np.all(grid.biomass_kg_m2[aquatic] == 0)
    assert np.all(grid.resource_kg[aquatic] == 0)
    assert np.all(grid.plant_condition[aquatic] == 0)


def test_ecology_initialization_is_seeded_and_reproducible(geography):
    first = EcologyGrid.create(seed=42, geography=geography)
    second = EcologyGrid.create(seed=42, geography=geography)
    different = EcologyGrid.create(seed=43, geography=geography)

    for name in ("soil_moisture", "fertility", "biomass_kg_m2", "resource_kg"):
        assert np.array_equal(getattr(first, name), getattr(second, name))
    assert not np.array_equal(first.biomass_kg_m2, different.biomass_kg_m2)


def test_static_biomes_follow_water_and_shore_geography(geography):
    assert np.all(geography.biome_id[geography.is_submerged] == AQUATIC)
    dry_shore = (~geography.is_submerged) & (geography.shore_influence > 0)
    assert np.any(dry_shore)
    assert np.all(geography.biome_id[dry_shore] == RIPARIAN)

    dry_inland = (~geography.is_submerged) & (geography.shore_influence == 0)
    assert set(np.unique(geography.biome_id[dry_inland])) == {MEADOW, WOODLAND}


def test_runtime_rng_use_cannot_change_static_biomes(geography):
    before = geography.biome_id.copy()
    EcologyGrid.create(seed=1, geography=geography)
    EcologyGrid.create(seed=999, geography=geography)

    assert np.array_equal(geography.biome_id, before)
