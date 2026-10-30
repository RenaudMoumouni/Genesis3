import numpy as np
import pytest

from genesis.modules.creatures.navigation import GridNavigator
from genesis.modules.geography import (
    GridGeography,
    TerrainBounds,
    WaterDataset,
    build_grid_geography,
    load_water_dataset,
)
from genesis.simulation.config import SimulationConfig


@pytest.fixture(scope="module")
def dataset():
    return load_water_dataset(SimulationConfig().resolved_world_data_path)


@pytest.fixture(scope="module")
def navigator(dataset):
    return GridNavigator(build_grid_geography(dataset), dataset)


def test_astar_is_stable_and_uses_numeric_tie_breaking(navigator):
    first = navigator.plan((2.5, 2.5), (12.5, 7.5))
    second = navigator.plan((2.5, 2.5), (12.5, 7.5))

    assert first == second == (820, 861, 862)
    assert tuple(navigator.cell_waypoint(cell) for cell in first) == (
        (2.5, 2.5),
        (7.5, 7.5),
        (12.5, 7.5),
    )


@pytest.mark.parametrize(
    ("start", "goal"),
    [((-100.01, 0), (0, 0)), ((0, 0), (100, 0)), ((0, -100.01), (0, 0))],
)
def test_astar_rejects_out_of_bounds_endpoints(navigator, start, goal):
    assert navigator.plan(start, goal) is None


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ((-92, -90.5), (-85, -90.5)),
        ((-95, -86), (-85, -86)),
        ((-95, -86), (-75, -86)),
    ],
)
def test_contour_tangent_entering_and_crossing_segments_are_rejected(navigator, start, end):
    assert not navigator.segment_is_walkable(start, end)


def test_partial_water_cell_is_judged_by_actual_segment(navigator):
    geography = navigator.geography
    assert geography.water_fraction[1, 2] == pytest.approx(2 / 25)
    assert not geography.is_submerged[1, 2]

    assert navigator.segment_is_walkable((-89, -94), (-86, -94))
    assert not navigator.segment_is_walkable((-89, -89), (-86, -89))


def test_diagonal_cannot_cut_between_two_blocked_orthogonal_cells():
    bounds = TerrainBounds(0, 10, 0, 10)
    blocked = np.array([[False, True], [True, False]], dtype=np.bool_)
    zeros = np.zeros((2, 2), dtype=np.float64)
    geography = GridGeography(
        cell_size_m=5,
        bounds=bounds,
        x_centers=np.array([2.5, 7.5]),
        z_centers=np.array([2.5, 7.5]),
        water_fraction=blocked.astype(np.float64),
        is_submerged=blocked,
        water_body_index=np.full((2, 2), -1, dtype=np.int16),
        signed_water_distance_m=np.ones((2, 2), dtype=np.float64),
        shore_influence=zeros.copy(),
        biome_id=np.zeros((2, 2), dtype=np.uint8),
        base_fertility=zeros.copy(),
    )
    dataset = WaterDataset(1, {}, bounds, ())

    assert GridNavigator(geography, dataset).plan((2.5, 2.5), (7.5, 7.5)) is None
