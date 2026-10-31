from __future__ import annotations

from dataclasses import dataclass
from dataclasses import asdict, replace
from fractions import Fraction
import math

import numpy as np
from numpy.typing import NDArray

from genesis.modules.geography import AQUATIC, MEADOW, RIPARIAN, WOODLAND, GridGeography
from genesis.modules.weather import WeatherState
from genesis.modules.weather import WeatherSystem
from genesis.modules.patches import ResourcePatchIndex
from genesis.simulation.config import SimulationConfig


@dataclass
class EcologyGrid:
    geography: GridGeography
    soil_moisture: NDArray[np.float64]
    fertility: NDArray[np.float64]
    biomass_kg_m2: NDArray[np.float64]
    plant_condition: NDArray[np.float64]
    resource_kg: NDArray[np.float64]
    static_revision: int = 1
    dynamic_revision: int = 0
    soil_revision: int = 0
    vegetation_revision: int = 0
    _soil_accumulator_seconds: Fraction = Fraction(0)
    _vegetation_accumulator_seconds: Fraction = Fraction(0)

    @classmethod
    def create(cls, seed: int, geography: GridGeography) -> "EcologyGrid":
        rng = np.random.default_rng(np.random.SeedSequence([seed, 0x45434F4C]))
        shape = geography.shape
        aquatic = geography.is_submerged

        fertility = np.clip(
            geography.base_fertility + rng.normal(0, 0.04, shape),
            0,
            1,
        ).astype(np.float64)
        soil_moisture = np.clip(
            0.25
            + 0.5 * geography.shore_influence
            + 0.15 * fertility
            + rng.normal(0, 0.02, shape),
            0,
            1,
        ).astype(np.float64)
        soil_moisture[aquatic] = 1

        carrying_capacity = np.choose(
            geography.biome_id,
            [0.0, 2.0, 0.8, 4.5],
        )
        biomass = (
            carrying_capacity * rng.uniform(0.35, 0.65, shape)
        ).astype(np.float64)
        biomass[aquatic] = 0

        condition = np.clip(0.45 + 0.55 * soil_moisture, 0, 1).astype(np.float64)
        condition[aquatic] = 0
        resource = _resource_from_biomass(biomass, geography.biome_id)

        return cls(
            geography=geography,
            soil_moisture=soil_moisture,
            fertility=fertility,
            biomass_kg_m2=biomass,
            plant_condition=condition,
            resource_kg=resource,
        )

    def advance_soil(
        self,
        weather: WeatherState,
        solar_light: float,
        elapsed_sim_seconds: Fraction,
    ) -> None:
        if not math.isfinite(solar_light) or not 0 <= solar_light <= 1:
            raise ValueError("solar_light must be finite and between 0 and 1")
        elapsed = _non_negative_fraction(elapsed_sim_seconds)
        self._soil_accumulator_seconds += elapsed
        step_seconds = Fraction(360)
        while self._soil_accumulator_seconds >= step_seconds:
            self._soil_accumulator_seconds -= step_seconds
            self._advance_soil_step(weather, solar_light, float(step_seconds))

    def _advance_soil_step(
        self,
        weather: WeatherState,
        solar_light: float,
        elapsed_seconds: float,
    ) -> None:
        hours = elapsed_seconds / 3600
        moisture = self.soil_moisture
        aquatic = self.geography.is_submerged

        infiltration_per_hour = (
            max(0.0, weather.precipitation_mm_h) / 150.0
            * 0.85
            * (1 - moisture)
        )
        shore_recharge_per_hour = (
            0.04 * self.geography.shore_influence * (1 - moisture)
        )
        evap_mm_h = (
            0.15
            + max(0.0, weather.temperature_c - 10) * 0.025
            + max(0.0, weather.wind_speed_m_s) * 0.02
        )
        atmosphere_factor = (1 - np.clip(weather.relative_humidity, 0, 1))
        light_factor = 0.25 + 0.75 * solar_light
        biomass_factor = 0.3 + 0.7 * np.clip(self.biomass_kg_m2 / 4.5, 0, 1)
        evapotranspiration_per_hour = (
            evap_mm_h / 150.0 * atmosphere_factor * light_factor * biomass_factor
        )
        drainage_per_hour = 0.08 * np.maximum(moisture - 0.75, 0)

        moisture += hours * (
            infiltration_per_hour
            + shore_recharge_per_hour
            - evapotranspiration_per_hour
            - drainage_per_hour
        )
        np.clip(moisture, 0, 1, out=moisture)
        moisture[aquatic] = 1
        self.soil_revision += 1
        self.dynamic_revision += 1

    def advance_vegetation(
        self,
        weather: WeatherState,
        solar_light: float,
        elapsed_sim_seconds: Fraction,
    ) -> None:
        if not math.isfinite(solar_light) or not 0 <= solar_light <= 1:
            raise ValueError("solar_light must be finite and between 0 and 1")
        elapsed = _non_negative_fraction(elapsed_sim_seconds)
        self._vegetation_accumulator_seconds += elapsed
        step_seconds = Fraction(3600)
        while self._vegetation_accumulator_seconds >= step_seconds:
            self._vegetation_accumulator_seconds -= step_seconds
            self._advance_vegetation_step(weather, solar_light, float(step_seconds))

    def consume_resource(self, flat_index: int, requested_kg: float) -> float:
        return self.consume_resources({flat_index: requested_kg}).get(flat_index, 0.0)

    def consume_resources(self, requested_by_cell: dict[int, float]) -> dict[int, float]:
        cell_count = self.geography.shape[0] * self.geography.shape[1]
        validated: list[tuple[int, float]] = []
        for flat_index, requested_kg in requested_by_cell.items():
            if isinstance(flat_index, bool) or not isinstance(flat_index, int):
                raise ValueError("flat_index must be an integer")
            if not 0 <= flat_index < cell_count:
                raise IndexError("flat_index is outside the ecology grid")
            if not math.isfinite(requested_kg) or requested_kg < 0:
                raise ValueError("requested_kg must be finite and non-negative")
            validated.append((flat_index, requested_kg))

        fractions = (0.0, 0.5, 0.6, 0.2)
        consumed: dict[int, float] = {}
        changed = False
        for flat_index, requested_kg in sorted(validated):
            available = float(self.resource_kg.flat[flat_index])
            actual = min(available, requested_kg)
            consumed[flat_index] = actual
            if actual == 0:
                continue
            fraction = fractions[int(self.geography.biome_id.flat[flat_index])]
            remaining = max(0.0, available - actual)
            biomass = (
                remaining / (25 * fraction) if fraction else 0
            )
            self.biomass_kg_m2.flat[flat_index] = biomass
            canonical_remaining = biomass * 25 * fraction
            self.resource_kg.flat[flat_index] = canonical_remaining
            consumed[flat_index] = available - canonical_remaining
            changed = True
        if changed:
            self.vegetation_revision += 1
            self.dynamic_revision += 1
        return consumed

    def _advance_vegetation_step(
        self,
        weather: WeatherState,
        solar_light: float,
        elapsed_seconds: float,
    ) -> None:
        hours = elapsed_seconds / 3600
        biome = self.geography.biome_id
        aquatic = self.geography.is_submerged
        carrying_capacity = np.choose(biome, [0.0, 2.0, 0.8, 4.5])
        growth_rate = np.choose(biome, [0.0, 0.005, 0.006, 0.004])

        temperature_factor = math.exp(-((weather.temperature_c - 20) / 15) ** 2)
        moisture_factor = np.clip(
            1 - np.abs(self.soil_moisture - 0.65) / 0.65,
            0,
            1,
        )
        condition = np.minimum.reduce((
            np.full(self.geography.shape, temperature_factor),
            moisture_factor,
            self.fertility,
        ))
        condition[aquatic] = 0
        capacity_fraction = np.divide(
            self.biomass_kg_m2,
            carrying_capacity,
            out=np.zeros_like(self.biomass_kg_m2),
            where=carrying_capacity > 0,
        )
        growth = (
            growth_rate
            * condition
            * solar_light
            * self.biomass_kg_m2
            * np.maximum(1 - capacity_fraction, 0)
        )
        loss = (0.00005 + 0.002 * (1 - condition) ** 2) * self.biomass_kg_m2
        self.biomass_kg_m2 += hours * (growth - loss)
        np.clip(self.biomass_kg_m2, 0, carrying_capacity, out=self.biomass_kg_m2)
        self.biomass_kg_m2[aquatic] = 0
        self.plant_condition[:] = condition
        self.resource_kg[:] = _resource_from_biomass(self.biomass_kg_m2, biome)
        self.vegetation_revision += 1
        self.dynamic_revision += 1

    def statistics(self, day_index: int, last_tick: int) -> "EcosystemStats":
        terrestrial = ~self.geography.is_submerged
        moisture = self.soil_moisture[terrestrial]
        names = ("aquatic", "riparian", "meadow", "woodland")
        counts = {
            name: int(np.count_nonzero(self.geography.biome_id == index))
            for index, name in enumerate(names)
        }
        return EcosystemStats(
            day_index=day_index,
            last_tick=last_tick,
            revision=self.dynamic_revision,
            mean_soil_moisture=float(np.mean(moisture)),
            min_soil_moisture=float(np.min(moisture)),
            max_soil_moisture=float(np.max(moisture)),
            total_biomass_kg=float(np.sum(self.biomass_kg_m2) * 25),
            stressed_cell_count=int(np.count_nonzero(terrestrial & (self.plant_condition < 0.35))),
            resource_rich_cell_count=int(np.count_nonzero(self.resource_kg >= 10)),
            biome_cell_counts=counts,
        )

    def to_dict(self) -> dict:
        return {
            "schema": 1,
            "static_revision": self.static_revision,
            "dynamic_revision": self.dynamic_revision,
            "soil_revision": self.soil_revision,
            "vegetation_revision": self.vegetation_revision,
            "soil_accumulator": _fraction_dict(self._soil_accumulator_seconds),
            "vegetation_accumulator": _fraction_dict(self._vegetation_accumulator_seconds),
            "soil_moisture": self.soil_moisture.ravel().tolist(),
            "fertility": self.fertility.ravel().tolist(),
            "biomass_kg_m2": self.biomass_kg_m2.ravel().tolist(),
            "plant_condition": self.plant_condition.ravel().tolist(),
            "resource_kg": self.resource_kg.ravel().tolist(),
        }

    @classmethod
    def from_dict(cls, data: dict, geography: GridGeography) -> "EcologyGrid":
        if data.get("schema") != 1:
            raise ValueError("Unsupported ecology grid schema")
        revisions = {
            name: _non_negative_int(data.get(name), name)
            for name in ("static_revision", "dynamic_revision", "soil_revision", "vegetation_revision")
        }
        arrays = {
            "soil_moisture": _state_array(data, "soil_moisture", geography.shape, 0, 1),
            "fertility": _state_array(data, "fertility", geography.shape, 0, 1),
            "biomass_kg_m2": _state_array(data, "biomass_kg_m2", geography.shape, 0, None),
            "plant_condition": _state_array(data, "plant_condition", geography.shape, 0, 1),
            "resource_kg": _state_array(data, "resource_kg", geography.shape, 0, None),
        }
        if np.any(arrays["biomass_kg_m2"][geography.is_submerged] != 0):
            raise ValueError("Aquatic cells cannot contain terrestrial biomass")
        expected_resource = _resource_from_biomass(arrays["biomass_kg_m2"], geography.biome_id)
        if not np.array_equal(arrays["resource_kg"], expected_resource):
            raise ValueError("Resource state does not match authoritative biomass")
        return cls(
            geography=geography,
            **arrays,
            **revisions,
            _soil_accumulator_seconds=_fraction_from_dict(data.get("soil_accumulator")),
            _vegetation_accumulator_seconds=_fraction_from_dict(data.get("vegetation_accumulator")),
        )


@dataclass(frozen=True)
class EcosystemStats:
    day_index: int
    last_tick: int
    revision: int
    mean_soil_moisture: float
    min_soil_moisture: float
    max_soil_moisture: float
    total_biomass_kg: float
    stressed_cell_count: int
    resource_rich_cell_count: int
    biome_cell_counts: dict[str, int]


class EcosystemSystem:
    def __init__(self, seed: int, config: SimulationConfig, geography: GridGeography):
        self.config = config
        self.geography = geography
        self.weather = WeatherSystem(seed=seed, config=config)
        self.grid = EcologyGrid.create(seed=seed, geography=geography)
        self.patches = ResourcePatchIndex(self.grid)
        self.last_soil_weather_revision = 0
        self.last_vegetation_weather_revision = 0
        self.stats = self.grid.statistics(day_index=0, last_tick=0)

    def advance(
        self,
        elapsed_sim_seconds: Fraction,
        tick_count: int,
        day_fraction: float,
    ) -> None:
        previous_soil = self.grid.soil_revision
        previous_vegetation = self.grid.vegetation_revision
        if tick_count % self.config.weather_step_ticks == 0:
            self.weather.advance(
                elapsed_sim_seconds * self.config.weather_step_ticks,
                day_fraction,
            )
        solar_light = _solar_light(day_fraction)
        if tick_count % self.config.soil_step_ticks == 0:
            self.grid.advance_soil(
                self.weather.state,
                solar_light,
                elapsed_sim_seconds * self.config.soil_step_ticks,
            )
        if self.grid.soil_revision != previous_soil:
            self.last_soil_weather_revision = self.weather.state.revision
        if tick_count % self.config.vegetation_step_ticks == 0:
            self.grid.advance_vegetation(
                self.weather.state,
                solar_light,
                elapsed_sim_seconds * self.config.vegetation_step_ticks,
            )
        if self.grid.vegetation_revision != previous_vegetation:
            self.last_vegetation_weather_revision = self.weather.state.revision
        if self.grid.dynamic_revision != self.stats.revision:
            day_index = tick_count // self.config.ticks_per_day
            self.stats = self.grid.statistics(day_index=day_index, last_tick=tick_count)

    def refresh_statistics(self, tick_count: int) -> None:
        self.stats = self.grid.statistics(
            day_index=tick_count // self.config.ticks_per_day,
            last_tick=tick_count,
        )

    def refresh_consumption_statistics(self, tick_count: int) -> None:
        self.stats = replace(
            self.stats,
            day_index=tick_count // self.config.ticks_per_day,
            last_tick=tick_count,
            revision=self.grid.dynamic_revision,
            total_biomass_kg=float(np.sum(self.grid.biomass_kg_m2) * 25),
            resource_rich_cell_count=int(np.count_nonzero(self.grid.resource_kg >= 10)),
        )

    def to_dict(self) -> dict:
        return {
            "schema": 1,
            "water_dataset_version": 1,
            "weather": self.weather.to_dict(),
            "grid": self.grid.to_dict(),
            "last_soil_weather_revision": self.last_soil_weather_revision,
            "last_vegetation_weather_revision": self.last_vegetation_weather_revision,
            "stats": asdict(self.stats),
        }

    def to_public_snapshot(self, include_static: bool, include_dynamic: bool) -> dict:
        if self.patches.revision != self.grid.vegetation_revision:
            self.patches.rebuild(self.grid)
        weather = self.weather.state
        snapshot = {
            "schema": 1,
            "revision": self.grid.dynamic_revision,
            "weather": {
                "revision": weather.revision,
                "regime": weather.regime.value,
                "temperatureC": weather.temperature_c,
                "relativeHumidity": weather.relative_humidity,
                "cloudCover": weather.cloud_cover,
                "precipitationMmH": weather.precipitation_mm_h,
                "windSpeedMS": weather.wind_speed_m_s,
                "windDirectionRad": weather.wind_direction_rad,
                "stormIntensity": weather.storm_intensity,
                "lightningEventId": weather.lightning_event_id,
            },
            "summary": {
                "revision": self.stats.revision,
                "dayIndex": self.stats.day_index,
                "lastTick": self.stats.last_tick,
                "meanSoilMoisture": self.stats.mean_soil_moisture,
                "minSoilMoisture": self.stats.min_soil_moisture,
                "maxSoilMoisture": self.stats.max_soil_moisture,
                "totalBiomassKg": self.stats.total_biomass_kg,
                "stressedCellCount": self.stats.stressed_cell_count,
                "resourceRichCellCount": self.stats.resource_rich_cell_count,
                "biomeCellCounts": dict(self.stats.biome_cell_counts),
                "patchRevision": self.patches.revision,
                "resourcePatches": self.patches.to_public_list(),
            },
        }
        if include_static or include_dynamic:
            rows, columns = self.geography.shape
            spatial = {
                "staticRevision": self.grid.static_revision,
                "width": columns,
                "height": rows,
                "cellSizeM": self.geography.cell_size_m,
                "minX": self.geography.bounds.min_x,
                "minZ": self.geography.bounds.min_z,
            }
            if include_static:
                spatial["static"] = {
                    "revision": self.grid.static_revision,
                    "biomeId": self.geography.biome_id.ravel().tolist(),
                    "waterFraction": self.geography.water_fraction.ravel().tolist(),
                    "shoreInfluence": self.geography.shore_influence.ravel().tolist(),
                    "fertility": self.grid.fertility.ravel().tolist(),
                }
            if include_dynamic:
                spatial["dynamic"] = {
                    "revision": self.grid.dynamic_revision,
                    "soilMoisture": self.grid.soil_moisture.ravel().tolist(),
                    "biomassKgM2": self.grid.biomass_kg_m2.ravel().tolist(),
                    "plantCondition": self.grid.plant_condition.ravel().tolist(),
                    "resourceKg": self.grid.resource_kg.ravel().tolist(),
                }
            snapshot["spatial"] = spatial
        return snapshot

    @classmethod
    def from_dict(
        cls,
        data: dict,
        seed: int,
        config: SimulationConfig,
        geography: GridGeography,
    ) -> "EcosystemSystem":
        if not isinstance(data, dict) or data.get("schema") != 1:
            raise ValueError("Unsupported ecosystem schema")
        if data.get("water_dataset_version") != 1:
            raise ValueError("Ecosystem geography version does not match canonical water data")
        system = cls.__new__(cls)
        system.config = config
        system.geography = geography
        system.weather = WeatherSystem.from_dict(data["weather"], config)
        system.grid = EcologyGrid.from_dict(data["grid"], geography)
        system.patches = ResourcePatchIndex(system.grid)
        system.last_soil_weather_revision = _non_negative_int(
            data.get("last_soil_weather_revision"), "last_soil_weather_revision",
        )
        system.last_vegetation_weather_revision = _non_negative_int(
            data.get("last_vegetation_weather_revision"), "last_vegetation_weather_revision",
        )
        expected = system.grid.statistics(
            day_index=int(data["stats"]["day_index"]),
            last_tick=int(data["stats"]["last_tick"]),
        )
        if asdict(expected) != data.get("stats"):
            raise ValueError("Ecosystem statistics do not match authoritative grid")
        system.stats = expected
        return system


def _resource_from_biomass(
    biomass_kg_m2: NDArray[np.float64],
    biome_id: NDArray[np.uint8],
) -> NDArray[np.float64]:
    harvestable_fraction = np.choose(
        biome_id,
        [0.0, 0.5, 0.6, 0.2],
    )
    return (biomass_kg_m2 * 25.0 * harvestable_fraction).astype(np.float64)


def _non_negative_fraction(value: Fraction) -> Fraction:
    if isinstance(value, bool):
        raise ValueError("elapsed_sim_seconds must be non-negative")
    try:
        elapsed = value if isinstance(value, Fraction) else Fraction(value)
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError("elapsed_sim_seconds must be finite") from exc
    if elapsed < 0:
        raise ValueError("elapsed_sim_seconds must be non-negative")
    return elapsed


def _fraction_dict(value: Fraction) -> dict[str, int]:
    return {"numerator": value.numerator, "denominator": value.denominator}


def _fraction_from_dict(value: dict | None) -> Fraction:
    if not isinstance(value, dict):
        raise ValueError("Invalid elapsed-time accumulator")
    try:
        result = Fraction(value["numerator"], value["denominator"])
    except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError("Invalid elapsed-time accumulator") from exc
    if result < 0:
        raise ValueError("Elapsed-time accumulator cannot be negative")
    return result


def _non_negative_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")
    return value


def _state_array(
    data: dict,
    name: str,
    shape: tuple[int, int],
    minimum: float | None,
    maximum: float | None,
) -> NDArray[np.float64]:
    try:
        array = np.asarray(data[name], dtype=np.float64)
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid ecology field: {name}") from exc
    if array.size != shape[0] * shape[1]:
        raise ValueError(f"Ecology field {name} has invalid shape")
    array = array.reshape(shape)
    if not np.isfinite(array).all():
        raise ValueError(f"Ecology field {name} contains non-finite values")
    if minimum is not None and np.any(array < minimum):
        raise ValueError(f"Ecology field {name} is below its minimum")
    if maximum is not None and np.any(array > maximum):
        raise ValueError(f"Ecology field {name} is above its maximum")
    return array


def _solar_light(day_fraction: float) -> float:
    if not 0.25 < day_fraction < 0.75:
        return 0.0
    return math.sin(math.pi * (day_fraction - 0.25) / 0.5)
