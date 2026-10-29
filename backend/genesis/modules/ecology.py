from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math

import numpy as np
from numpy.typing import NDArray

from genesis.modules.geography import AQUATIC, MEADOW, RIPARIAN, WOODLAND, GridGeography
from genesis.modules.weather import WeatherState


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
    _soil_accumulator_seconds: Fraction = Fraction(0)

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
        self.dynamic_revision += 1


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
