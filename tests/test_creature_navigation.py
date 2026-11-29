import math

import numpy as np
import pytest

from genesis.modules.creatures.navigation import (
    GridNavigator,
    advance_route,
    build_bank_access_points,
)
from genesis.modules.creatures.state import CreatureState
from genesis.modules.geography import (
    GridGeography,
    TerrainBounds,
    WaterDataset,
    build_grid_geography,
    load_water_dataset,
    signed_distance_to_contour,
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


def test_astar_reuses_canonical_grid_edge_validation(navigator):
    navigator.plan((2.5, 2.5), (92.5, 92.5))
    cached_edges = len(navigator._edge_walkability)

    navigator.plan((2.5, 2.5), (92.5, 92.5))

    assert cached_edges > 0
    assert len(navigator._edge_walkability) == cached_edges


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


@pytest.mark.parametrize(
    ("water_body_id", "start"),
    [
        ("legacy-southwest-pond", (2.5, 2.5)),
        ("legacy-southwest-pond", (-97.5, -72.5)),
        ("central-valley-lake", (2.5, 2.5)),
        ("central-valley-lake", (-52.5, -17.5)),
        ("northeast-meadow-pond", (2.5, 2.5)),
        ("northeast-meadow-pond", (57.5, 72.5)),
    ],
)
def test_bank_access_is_dry_in_bounds_and_reachable(dataset, navigator, water_body_id, start):
    access_points = build_bank_access_points(dataset, navigator)
    body = next(body for body in dataset.water_bodies if body.id == water_body_id)
    candidates = [point for point in access_points if point.water_body_id == water_body_id]

    assert candidates
    assert all(
        signed_distance_to_contour(point.x_m, point.z_m, body.contour) >= navigator.clearance_m
        for point in candidates
    )
    route = next(
        route
        for point in candidates
        if (route := navigator.plan(start, (point.x_m, point.z_m))) is not None
    )
    assert all(
        navigator.segment_is_walkable(navigator.cell_waypoint(first), navigator.cell_waypoint(second))
        for first, second in zip(route, route[1:])
    )


def test_motion_consumes_multiple_waypoints_without_overshoot(navigator):
    animal = CreatureState(
        id="herbivore-0001",
        species_id="roe-deer",
        x_m=2.5,
        z_m=2.5,
        path=(820, 861, 862),
    )

    result = advance_route(animal, navigator, 20)

    expected_distance = math.sqrt(50) + 5
    assert result.reached_end
    assert not result.needs_replan
    assert result.moved_distance_m == pytest.approx(expected_distance)
    assert result.remaining_distance_m == pytest.approx(20 - expected_distance)
    assert (animal.x_m, animal.z_m) == (12.5, 7.5)
    assert animal.waypoint_index == 3
    assert animal.heading_rad == pytest.approx(math.pi / 2)


def test_motion_stops_partway_without_overshoot(navigator):
    animal = CreatureState(
        id="herbivore-0001",
        species_id="roe-deer",
        x_m=2.5,
        z_m=2.5,
        path=(820, 861),
    )

    result = advance_route(animal, navigator, 3)

    assert not result.reached_end
    assert result.remaining_distance_m == 0
    assert result.moved_distance_m == pytest.approx(3)
    assert animal.x_m == pytest.approx(2.5 + 3 / math.sqrt(2))
    assert animal.z_m == pytest.approx(2.5 + 3 / math.sqrt(2))


def test_motion_finishes_at_continuous_metric_target(navigator):
    animal = CreatureState(
        id="herbivore-0001",
        species_id="roe-deer",
        x_m=2.5,
        z_m=2.5,
        target_x_m=4.0,
        target_z_m=3.0,
    )

    result = advance_route(animal, navigator, 5)

    assert result.reached_end
    assert (animal.x_m, animal.z_m) == (4.0, 3.0)
    assert result.moved_distance_m == pytest.approx(math.sqrt(2.5))
    assert result.remaining_distance_m == pytest.approx(5 - math.sqrt(2.5))


def test_motion_reuses_validation_for_an_unchanged_static_route(monkeypatch, navigator):
    animal = CreatureState(
        id="herbivore-0001",
        species_id="roe-deer",
        x_m=2.5,
        z_m=2.5,
        path=(820, 861),
    )
    original = navigator.segment_is_walkable
    calls = 0

    def counted(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(navigator, "segment_is_walkable", counted)
    advance_route(animal, navigator, 1)
    first_calls = calls
    advance_route(animal, navigator, 1)

    assert first_calls > 0
    assert calls == first_calls


def test_motion_invalidated_segment_stops_and_requests_replan(navigator):
    animal = CreatureState(
        id="herbivore-0001",
        species_id="roe-deer",
        x_m=-77.5,
        z_m=-42.5,
        path=(450,),
    )

    result = advance_route(animal, navigator, 10)

    assert result.needs_replan
    assert not result.reached_end
    assert result.moved_distance_m == 0
    assert result.remaining_distance_m == 10
    assert (animal.x_m, animal.z_m) == (-77.5, -42.5)
