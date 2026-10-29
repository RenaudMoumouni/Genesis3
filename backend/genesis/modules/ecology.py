from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from genesis.modules.geography import AQUATIC, MEADOW, RIPARIAN, WOODLAND, GridGeography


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


def _resource_from_biomass(
    biomass_kg_m2: NDArray[np.float64],
    biome_id: NDArray[np.uint8],
) -> NDArray[np.float64]:
    harvestable_fraction = np.choose(
        biome_id,
        [0.0, 0.5, 0.6, 0.2],
    )
    return (biomass_kg_m2 * 25.0 * harvestable_fraction).astype(np.float64)
