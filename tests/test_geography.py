import json

import numpy as np
import pytest

from genesis.modules.geography import (
    build_grid_geography,
    load_water_dataset,
    point_in_polygon,
    signed_distance_to_contour,
)
from genesis.simulation.config import SimulationConfig


@pytest.fixture(scope="module")
def dataset():
    return load_water_dataset(SimulationConfig().resolved_world_data_path)


@pytest.fixture(scope="module")
def grid(dataset):
    return build_grid_geography(dataset)


def test_loads_exact_canonical_coordinate_system(dataset):
    assert dataset.version == 1
    assert dataset.bounds.min_x == -100
    assert dataset.bounds.max_x == 100
    assert dataset.bounds.min_z == -100
    assert dataset.bounds.max_z == 100
    assert dataset.coordinate_system["units"] == "metres"
    assert dataset.coordinate_system["xAxis"] == "east"
    assert dataset.coordinate_system["yAxis"] == "up"
    assert dataset.coordinate_system["zAxis"] == "south"
    assert [body.id for body in dataset.water_bodies] == [
        "legacy-southwest-pond",
        "central-valley-lake",
        "northeast-meadow-pond",
    ]


def test_polygon_queries_match_shared_frontend_fixtures(dataset):
    lake = dataset.water_bodies[1]

    assert point_in_polygon(-50, -45, lake.contour) is True
    assert point_in_polygon(0, 0, lake.contour) is False
    assert point_in_polygon(*lake.contour[0], lake.contour) is True
    assert signed_distance_to_contour(-50, -45, lake.contour) < 0
    assert signed_distance_to_contour(0, 0, lake.contour) > 0
    assert signed_distance_to_contour(*lake.contour[0], lake.contour) == pytest.approx(0)


def test_grid_uses_five_metre_row_major_cells(grid):
    assert grid.shape == (40, 40)
    assert grid.cell_size_m == 5
    assert grid.x_centers[0] == -97.5
    assert grid.x_centers[-1] == 97.5
    assert grid.z_centers[0] == -97.5
    assert grid.z_centers[-1] == 97.5
    assert grid.flat_index(0, 0) == 0
    assert grid.flat_index(39, 39) == 1599
    assert grid.cell_for(-97.5, -97.5) == (0, 0)
    assert grid.cell_for(99.999, 99.999) == (39, 39)
    assert grid.cell_for(100, 0) is None


def test_submerged_mask_uses_cell_centres(dataset, grid):
    for row, z in enumerate(grid.z_centers):
        for column, x in enumerate(grid.x_centers):
            expected = any(point_in_polygon(x, z, body.contour) for body in dataset.water_bodies)
            assert bool(grid.is_submerged[row, column]) is expected

    assert np.all(grid.water_body_index[grid.is_submerged] >= 0)
    assert np.all(grid.water_body_index[~grid.is_submerged] == -1)


def test_water_fraction_uses_fixed_twenty_five_sample_pattern(grid):
    assert grid.water_fraction[1, 2] == pytest.approx(2 / 25)
    assert grid.water_fraction[11, 10] == 1
    assert np.all(grid.water_fraction >= 0)
    assert np.all(grid.water_fraction <= 1)
    assert np.allclose(grid.water_fraction * 25, np.round(grid.water_fraction * 25))


def test_shore_influence_is_progressive_and_bounded(grid):
    assert np.all(grid.shore_influence[grid.is_submerged] == 1)
    assert np.any((grid.shore_influence > 0) & (~grid.is_submerged))
    assert np.any(grid.shore_influence == 0)
    assert np.all((grid.shore_influence >= 0) & (grid.shore_influence <= 1))

    influenced = (~grid.is_submerged) & (grid.shore_influence > 0)
    nearest = np.argmax(grid.shore_influence * influenced)
    farthest = np.argmin(np.where(influenced, grid.shore_influence, np.inf))
    assert grid.shore_influence.flat[nearest] > grid.shore_influence.flat[farthest]


def test_grid_static_fields_are_finite_and_bounded(grid):
    assert np.isfinite(grid.signed_water_distance_m).all()
    assert np.isfinite(grid.base_fertility).all()
    assert np.all((grid.base_fertility >= 0) & (grid.base_fertility <= 1))
    assert set(np.unique(grid.biome_id)).issubset({0, 1, 2, 3})


def test_canonical_geography_is_cached_and_immutable(dataset, grid):
    path = SimulationConfig().resolved_world_data_path

    assert load_water_dataset(path) is dataset
    assert build_grid_geography(dataset) is grid
    for field in (
        grid.water_fraction,
        grid.is_submerged,
        grid.water_body_index,
        grid.signed_water_distance_m,
        grid.shore_influence,
        grid.biome_id,
        grid.base_fertility,
    ):
        assert field.flags.writeable is False


@pytest.mark.parametrize("mutation", ["clockwise", "self_intersection", "outside_bounds"])
def test_loader_rejects_invalid_contours(tmp_path, mutation):
    source = SimulationConfig().resolved_world_data_path
    data = json.loads(source.read_text(encoding="utf-8"))
    body = data["waterBodies"][0]
    if mutation == "clockwise":
        body["contour"].reverse()
    elif mutation == "self_intersection":
        body["contour"] = [[-10, -10], [10, 10], [-10, 10], [10, -10]]
    else:
        body["contour"][0] = [-101, -101]
    path = tmp_path / "invalid-water.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(ValueError):
        load_water_dataset(path)
