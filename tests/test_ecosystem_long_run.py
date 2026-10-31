import copy
import math
import time

import numpy as np
import pytest

from genesis.simulation.world import WorldState


def _without_creature_updates(world: WorldState) -> WorldState:
    world.creatures.advance = lambda *_args: None
    return world


def _assert_bounded(world: WorldState):
    grid = world.ecosystem.grid
    weather = world.ecosystem.weather.state
    for field in (
        grid.soil_moisture,
        grid.fertility,
        grid.biomass_kg_m2,
        grid.plant_condition,
        grid.resource_kg,
    ):
        assert np.isfinite(field).all()
    assert np.all((grid.soil_moisture >= 0) & (grid.soil_moisture <= 1))
    assert np.all((grid.fertility >= 0) & (grid.fertility <= 1))
    assert np.all((grid.plant_condition >= 0) & (grid.plant_condition <= 1))
    assert np.all(grid.biomass_kg_m2 >= 0)
    assert np.all(grid.resource_kg >= 0)
    assert all(math.isfinite(value) for value in (
        weather.temperature_c,
        weather.relative_humidity,
        weather.cloud_cover,
        weather.precipitation_mm_h,
        weather.wind_speed_m_s,
        weather.storm_intensity,
    ))


def test_thirty_day_headless_run_is_reproducible_and_varied():
    first = _without_creature_updates(WorldState(seed=42))
    second = _without_creature_updates(WorldState(seed=42))
    regimes = set()
    moisture_samples = []
    biomass_samples = []

    for _ in range(30 * 48):
        first.run_ticks(500)
        second.run_ticks(500)
        regimes.add(first.ecosystem.weather.state.regime)
        moisture_samples.append(float(np.mean(first.ecosystem.grid.soil_moisture)))
        biomass_samples.append(float(np.sum(first.ecosystem.grid.biomass_kg_m2)))

    assert first.to_dict() == second.to_dict()
    assert len(regimes) >= 3
    assert max(moisture_samples) > min(moisture_samples)
    differences = np.diff(biomass_samples)
    assert np.any(differences > 0)
    assert np.any(differences < 0)
    _assert_bounded(first)


@pytest.mark.benchmark
def test_ninety_day_ecosystem_only_restores_exactly_under_thirty_seconds():
    uninterrupted = _without_creature_updates(WorldState(seed=7))
    started = time.perf_counter()
    uninterrupted.run_ticks(90 * 24_000)
    elapsed = time.perf_counter() - started

    split = _without_creature_updates(WorldState(seed=7))
    split.run_ticks(45 * 24_000)
    restored = _without_creature_updates(
        WorldState.from_dict(copy.deepcopy(split.to_dict()))
    )
    restored.run_ticks(45 * 24_000)

    assert restored.to_dict() == uninterrupted.to_dict()
    assert elapsed < 30
    _assert_bounded(uninterrupted)
