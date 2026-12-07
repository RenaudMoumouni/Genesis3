import hashlib
import json
from pathlib import Path

import pytest

from genesis.simulation.config import SimulationConfig
from genesis.simulation.world import WorldState


def test_string_dataset_path_is_normalized():
    assert isinstance(SimulationConfig(world_data_path="water.json").world_data_path, Path)


@pytest.mark.parametrize("size", [200, 500, 1000])
def test_profiles_and_sector_partition(size):
    config = SimulationConfig.for_world_profile(size)
    assert config.world_width_m == config.world_length_m == size
    assert config.cell_size_m == 5
    assert config.creature_population == 10
    sectors = list(config.sectors())
    assert len(sectors) == (size // 100) ** 2
    cells = {(r, c) for rows, columns in sectors
             for r in range(rows.start, rows.stop) for c in range(columns.start, columns.stop)}
    assert cells == {(r, c) for r in range(size // 5) for c in range(size // 5)}


def test_historical_initial_fingerprint():
    world = WorldState(seed=7)
    payload = json.dumps(world.to_dict(), sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(payload.encode()).hexdigest() == "6f3fc968f68a729d5e46ae8abf2fdb163a156af7c316268320f130d1f453000e"


@pytest.mark.parametrize("overrides", [
    {"world_width_m": 201}, {"world_length_m": False}, {"cell_size_m": 10},
    {"sector_size_m": 3}, {"world_width_m": 0},
])
def test_invalid_world_dimensions(overrides):
    with pytest.raises(ValueError):
        SimulationConfig(**overrides)


@pytest.mark.parametrize("size", [200, 500, 1000])
def test_world_geometry_navigation_and_restore(size):
    config = SimulationConfig.for_world_profile(size)
    world = WorldState(seed=7, config=config)
    geography = world.ecosystem.geography
    assert geography.shape == (size // 5, size // 5)
    assert geography.cell_for(-size / 2, -size / 2) == (0, 0)
    assert geography.cell_for(size / 2, 0) is None
    assert len(world.creatures.creatures) == 10
    navigator = world.creatures.navigator
    route = navigator.plan((-size / 2 + 2.5, size / 2 - 2.5), (size / 2 - 2.5, size / 2 - 2.5))
    assert route is not None
    world.run_ticks(101)
    restored = WorldState.from_dict(world.to_dict())
    world.run_ticks(1000)
    restored.run_ticks(1000)
    assert restored.to_dict() == world.to_dict()


@pytest.mark.parametrize("seed, expected", [
    (7, "345f2646e0e403639bc685ab2fe15d0fbaf8960914b3dc2e2bf0e283928b569e"),
    (42, "0c6ace050c8cf04899497883f5c33a6ffc7e4bf5c78693eb98535bd2884382c9"),
])
def test_historical_one_day_fingerprint(seed, expected):
    world = WorldState(seed=seed)
    world.run_ticks(24000)
    payload = json.dumps(world.to_dict(), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    assert hashlib.sha256(payload.encode()).hexdigest() == expected
