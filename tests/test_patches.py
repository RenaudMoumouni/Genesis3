import numpy as np
import pytest

from genesis.modules.ecology import EcologyGrid
from genesis.modules.geography import build_grid_geography, load_water_dataset
from genesis.modules.patches import ResourcePatchIndex
from genesis.simulation.config import SimulationConfig


def _grid() -> EcologyGrid:
    config = SimulationConfig()
    geography = build_grid_geography(load_water_dataset(config.resolved_world_data_path))
    grid = EcologyGrid.create(seed=4, geography=geography)
    grid.resource_kg[:] = 0
    grid.plant_condition[:] = 0.8
    return grid


def test_four_neighbour_patches_have_stable_ids_and_derived_metrics():
    grid = _grid()
    cells = (400, 401, 440)
    grid.resource_kg.ravel()[list(cells)] = (12, 15, 18)
    index = ResourcePatchIndex(grid)

    assert len(index.patches) == 1
    patch = index.patches[0]
    assert patch.id == "plant:400"
    assert patch.cell_indices == cells
    assert patch.area_m2 == 75
    assert patch.resource_kg == 45
    assert patch.condition == pytest.approx(0.8)
    assert index.to_public_list() == ResourcePatchIndex(grid).to_public_list()


def test_patch_split_merge_and_spatial_queries_are_deterministic():
    grid = _grid()
    flat = grid.resource_kg.ravel()
    flat[[0, 1, 2]] = 11
    index = ResourcePatchIndex(grid)
    assert [patch.id for patch in index.patches] == ["plant:0"]

    flat[1] = 0
    index.rebuild(grid)
    assert [patch.id for patch in index.patches] == ["plant:0", "plant:2"]
    assert index.patch_at(-99.9, -99.9).id == "plant:0"
    assert index.patch_at(100, 0) is None


def test_aquatic_resource_cells_never_form_plant_patches():
    grid = _grid()
    aquatic = np.flatnonzero(grid.geography.is_submerged.ravel())[0]
    grid.resource_kg.ravel()[aquatic] = 100

    assert ResourcePatchIndex(grid).patches == ()
