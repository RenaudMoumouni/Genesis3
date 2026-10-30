import numpy as np
import pytest
from fractions import Fraction
import math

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
from genesis.modules.weather import WeatherRegime, WeatherState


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


def _weather(
    *, temperature: float = 18, humidity: float = 0.6, precipitation: float = 0,
    wind: float = 3,
) -> WeatherState:
    return WeatherState(
        temperature_c=temperature,
        relative_humidity=humidity,
        cloud_cover=0.4,
        precipitation_mm_h=precipitation,
        wind_speed_m_s=wind,
        wind_direction_rad=0,
        storm_intensity=0,
        regime=WeatherRegime.RAIN if precipitation else WeatherRegime.CLEAR,
        episode_remaining_seconds=3600,
        episode_duration_seconds=3600,
    )


def test_rain_increases_dry_cell_soil_moisture(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    dry = ~geography.is_submerged
    before = float(np.mean(grid.soil_moisture[dry]))

    grid.advance_soil(_weather(precipitation=20, humidity=0.95), 0.4, Fraction(360))

    assert float(np.mean(grid.soil_moisture[dry])) > before


def test_hot_windy_dry_weather_reduces_soil_moisture(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    dry = ~geography.is_submerged
    before = float(np.mean(grid.soil_moisture[dry]))

    grid.advance_soil(
        _weather(temperature=40, humidity=0.1, wind=18),
        solar_light=1,
        elapsed_sim_seconds=Fraction(360),
    )

    assert float(np.mean(grid.soil_moisture[dry])) < before


def test_prolonged_dry_period_reduces_inland_soil_moisture(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    inland = (~geography.is_submerged) & (geography.shore_influence == 0)
    before = float(np.mean(grid.soil_moisture[inland]))

    grid.advance_soil(
        _weather(temperature=30, humidity=0.25, precipitation=0, wind=8),
        solar_light=0.7,
        elapsed_sim_seconds=Fraction(14 * 86_400),
    )

    assert float(np.mean(grid.soil_moisture[inland])) < before - 0.02


def test_prolonged_moderate_rain_recharges_soil_without_exceeding_bounds(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    terrestrial = ~geography.is_submerged
    before = float(np.mean(grid.soil_moisture[terrestrial]))

    grid.advance_soil(
        _weather(temperature=15, humidity=0.8, precipitation=2, wind=2),
        solar_light=0.3,
        elapsed_sim_seconds=Fraction(7 * 86_400),
    )

    assert float(np.mean(grid.soil_moisture[terrestrial])) > before
    assert np.all((grid.soil_moisture >= 0) & (grid.soil_moisture <= 1))


def test_shore_recharge_is_progressive_and_aquatic_cells_stay_saturated(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    dry = ~geography.is_submerged
    grid.soil_moisture[dry] = 0.3
    grid.advance_soil(_weather(humidity=1), 0, Fraction(360))

    shore = dry & (geography.shore_influence > 0.7)
    inland = dry & (geography.shore_influence == 0)
    assert float(np.mean(grid.soil_moisture[shore])) > float(np.mean(grid.soil_moisture[inland]))
    assert np.all(grid.soil_moisture[geography.is_submerged] == 1)
    assert np.isfinite(grid.soil_moisture).all()
    assert np.all((grid.soil_moisture >= 0) & (grid.soil_moisture <= 1))


def test_soil_zero_elapsed_is_noop(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    before = grid.soil_moisture.copy()

    grid.advance_soil(_weather(precipitation=30), 1, Fraction(0))

    assert np.array_equal(grid.soil_moisture, before)
    assert grid.dynamic_revision == 0


def test_soil_batching_consumes_identical_six_minute_substeps(geography):
    batched = EcologyGrid.create(seed=42, geography=geography)
    granular = EcologyGrid.create(seed=42, geography=geography)
    weather = _weather(precipitation=8, humidity=0.8)

    batched.advance_soil(weather, 0.7, Fraction(720))
    for _ in range(12):
        granular.advance_soil(weather, 0.7, Fraction(60))

    assert np.array_equal(batched.soil_moisture, granular.soil_moisture)
    assert batched.dynamic_revision == granular.dynamic_revision == 2


def test_favorable_conditions_grow_biomass_below_carrying_capacity(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    dry = ~geography.is_submerged
    grid.soil_moisture[dry] = 0.65
    before = float(np.sum(grid.biomass_kg_m2))

    grid.advance_vegetation(_weather(temperature=20, humidity=0.6), 1, Fraction(3600))

    assert float(np.sum(grid.biomass_kg_m2)) > before


def test_normal_night_stops_photosynthesis_without_generalized_stress(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    terrestrial = ~geography.is_submerged
    grid.soil_moisture[terrestrial] = 0.65
    grid.fertility[terrestrial] = 1
    before = grid.biomass_kg_m2.copy()

    grid.advance_vegetation(
        _weather(temperature=20, humidity=0.6),
        solar_light=0,
        elapsed_sim_seconds=Fraction(3600),
    )

    assert np.all(grid.plant_condition[terrestrial] == 1)
    assert np.count_nonzero(terrestrial & (grid.plant_condition < 0.35)) == 0
    assert np.allclose(grid.biomass_kg_m2, before * (1 - 0.00005))


def test_extreme_temperature_causes_stress_and_biomass_loss(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    terrestrial = ~geography.is_submerged
    grid.soil_moisture[terrestrial] = 0.65
    grid.fertility[terrestrial] = 1
    before = float(np.sum(grid.biomass_kg_m2))

    grid.advance_vegetation(
        _weather(temperature=45, humidity=0.6),
        solar_light=1,
        elapsed_sim_seconds=Fraction(3600),
    )

    assert np.all(grid.plant_condition[terrestrial] < 0.35)
    assert float(np.sum(grid.biomass_kg_m2)) < before


def test_prolonged_drought_accumulates_measurable_biomass_loss(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    terrestrial = ~geography.is_submerged
    grid.soil_moisture[terrestrial] = 0
    before = float(np.sum(grid.biomass_kg_m2))

    grid.advance_vegetation(
        _weather(temperature=25, humidity=0.2),
        solar_light=0.7,
        elapsed_sim_seconds=Fraction(72 * 3600),
    )

    assert float(np.sum(grid.biomass_kg_m2)) < before * 0.9


def test_drought_and_heat_degrade_biomass_without_crossing_bounds(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    dry = ~geography.is_submerged
    grid.soil_moisture[dry] = 0
    before = float(np.sum(grid.biomass_kg_m2))

    grid.advance_vegetation(_weather(temperature=45, humidity=0.1), 1, Fraction(3600))

    assert float(np.sum(grid.biomass_kg_m2)) < before
    assert np.all(grid.biomass_kg_m2 >= 0)
    assert np.all(grid.biomass_kg_m2[geography.biome_id == RIPARIAN] <= 2)
    assert np.all(grid.biomass_kg_m2[geography.biome_id == MEADOW] <= 0.8)
    assert np.all(grid.biomass_kg_m2[geography.biome_id == WOODLAND] <= 4.5)
    assert np.all(grid.biomass_kg_m2[geography.is_submerged] == 0)


def test_vegetation_batching_consumes_identical_hourly_substeps(geography):
    batched = EcologyGrid.create(seed=42, geography=geography)
    granular = EcologyGrid.create(seed=42, geography=geography)
    weather = _weather(temperature=20)

    batched.advance_vegetation(weather, 0.8, Fraction(7200))
    for _ in range(12):
        granular.advance_vegetation(weather, 0.8, Fraction(600))

    assert np.array_equal(batched.biomass_kg_m2, granular.biomass_kg_m2)
    assert np.array_equal(batched.resource_kg, granular.resource_kg)
    assert batched.dynamic_revision == granular.dynamic_revision == 2


def test_resources_are_derived_from_current_biomass_and_biome(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    grid.advance_vegetation(_weather(temperature=20), 0.8, Fraction(3600))
    fractions = np.choose(geography.biome_id, [0.0, 0.5, 0.6, 0.2])

    expected = grid.biomass_kg_m2 * 25 * fractions

    assert np.array_equal(grid.resource_kg, expected)
    assert not hasattr(grid, "set_resource")


def test_statistics_are_derived_from_authoritative_cells(geography):
    grid = EcologyGrid.create(seed=42, geography=geography)
    stats = grid.statistics(day_index=3, last_tick=72_000)
    terrestrial = ~geography.is_submerged

    assert sum(stats.biome_cell_counts.values()) == 1600
    assert stats.total_biomass_kg == pytest.approx(float(np.sum(grid.biomass_kg_m2)) * 25)
    assert stats.mean_soil_moisture == pytest.approx(float(np.mean(grid.soil_moisture[terrestrial])))
    assert stats.min_soil_moisture == pytest.approx(float(np.min(grid.soil_moisture[terrestrial])))
    assert stats.max_soil_moisture == pytest.approx(float(np.max(grid.soil_moisture[terrestrial])))
    assert stats.day_index == 3
    assert stats.last_tick == 72_000
    assert stats.revision == grid.dynamic_revision
    assert all(math.isfinite(value) for value in (
        stats.total_biomass_kg,
        stats.mean_soil_moisture,
        stats.min_soil_moisture,
        stats.max_soil_moisture,
    ))
