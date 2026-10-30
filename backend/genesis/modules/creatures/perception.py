from __future__ import annotations

from dataclasses import dataclass
import math
from typing import TYPE_CHECKING, Iterable

import numpy as np

from genesis.modules.creatures.state import BehaviorState, CreatureState

if TYPE_CHECKING:
    from genesis.modules.ecology import EcosystemSystem


_EXPLORATION_CACHE: dict[int, tuple[tuple[int, float, float], ...]] = {}


@dataclass(frozen=True)
class FoodCandidate:
    flat_index: int
    x_m: float
    z_m: float
    distance_m: float
    resource_kg: float


@dataclass(frozen=True)
class CreatureObservation:
    creature_id: str
    behavior: BehaviorState
    x_m: float
    z_m: float
    energy: float
    hydration: float
    stamina: float
    health: float
    alive: bool
    target_kind: str | None
    target_cell: int | None
    target_x_m: float | None
    target_z_m: float | None
    target_valid: bool
    at_target: bool
    at_food: bool
    at_bank: bool
    food: tuple[FoodCandidate, ...]
    bank_points: tuple[tuple[str, float, float, int, float], ...]
    exploration_cells: tuple[tuple[int, float, float], ...]


def build_observation(
    creature: CreatureState,
    ecosystem: EcosystemSystem,
    bank_points: Iterable[object],
) -> CreatureObservation:
    geography = ecosystem.geography
    rows, columns = geography.shape
    distances = np.hypot(
        geography.x_centers[np.newaxis, :] - creature.x_m,
        geography.z_centers[:, np.newaxis] - creature.z_m,
    )
    visible = np.flatnonzero((ecosystem.grid.resource_kg > 0) & (distances <= 35))
    ordered_visible = sorted(
        (int(index) for index in visible),
        key=lambda index: (float(distances.flat[index]), index),
    )
    food = tuple(
        FoodCandidate(
            flat_index=index,
            x_m=float(geography.x_centers[index % columns]),
            z_m=float(geography.z_centers[index // columns]),
            distance_m=float(distances.flat[index]),
            resource_kg=float(ecosystem.grid.resource_kg.flat[index]),
        )
        for index in ordered_visible
    )
    exploration = _EXPLORATION_CACHE.get(id(geography))
    if exploration is None:
        exploration = tuple(
            (
                int(index),
                float(geography.x_centers[index % columns]),
                float(geography.z_centers[index // columns]),
            )
            for index in np.flatnonzero(~geography.is_submerged)
        )
        _EXPLORATION_CACHE[id(geography)] = exploration

    normalized_banks = tuple(sorted(
        [(
            str(point.water_body_id),
            float(point.x_m),
            float(point.z_m),
            int(point.cell_index),
            math.hypot(float(point.x_m) - creature.x_m, float(point.z_m) - creature.z_m),
        ) for point in bank_points],
        key=lambda point: (point[4], point[0], point[3]),
    ))
    current_cell = geography.cell_for(creature.x_m, creature.z_m)
    current_flat = (
        geography.flat_index(*current_cell)
        if current_cell is not None
        else None
    )
    food_indices = {candidate.flat_index for candidate in food}
    exploration_indices = {candidate[0] for candidate in exploration}
    bank_matches_target = any(
        creature.target_x_m == point[1] and creature.target_z_m == point[2]
        for point in normalized_banks
    )
    if creature.target_kind == "food":
        target_valid = creature.target_cell in food_indices
    elif creature.target_kind == "water":
        target_valid = bank_matches_target
    elif creature.target_kind == "explore":
        target_valid = creature.target_cell in exploration_indices
    else:
        target_valid = creature.target_kind is None

    return CreatureObservation(
        creature_id=creature.id,
        behavior=creature.behavior,
        x_m=creature.x_m,
        z_m=creature.z_m,
        energy=creature.energy,
        hydration=creature.hydration,
        stamina=creature.stamina,
        health=creature.health,
        alive=creature.alive,
        target_kind=creature.target_kind,
        target_cell=creature.target_cell,
        target_x_m=creature.target_x_m,
        target_z_m=creature.target_z_m,
        target_valid=target_valid,
        at_target=(
            creature.target_x_m is not None
            and creature.target_z_m is not None
            and math.hypot(
                creature.target_x_m - creature.x_m,
                creature.target_z_m - creature.z_m,
            ) <= 1e-9
        ),
        at_food=current_flat == creature.target_cell and current_flat in food_indices,
        at_bank=any(point[4] <= 1 for point in normalized_banks),
        food=food,
        bank_points=normalized_banks,
        exploration_cells=exploration,
    )
