from __future__ import annotations

from dataclasses import dataclass
import math
from typing import TYPE_CHECKING, Iterable

from genesis.modules.creatures.state import BehaviorState, CreatureState

if TYPE_CHECKING:
    from genesis.modules.ecology import EcosystemSystem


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
    target_valid: bool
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
    food: list[FoodCandidate] = []
    exploration: list[tuple[int, float, float]] = []
    for row in range(rows):
        z_m = float(geography.z_centers[row])
        for column in range(columns):
            flat_index = geography.flat_index(row, column)
            x_m = float(geography.x_centers[column])
            if not geography.is_submerged[row, column]:
                exploration.append((flat_index, x_m, z_m))
            resource_kg = float(ecosystem.grid.resource_kg[row, column])
            if resource_kg <= 0:
                continue
            distance_m = math.hypot(x_m - creature.x_m, z_m - creature.z_m)
            if distance_m <= 35:
                food.append(FoodCandidate(
                    flat_index=flat_index,
                    x_m=x_m,
                    z_m=z_m,
                    distance_m=distance_m,
                    resource_kg=resource_kg,
                ))
    food.sort(key=lambda candidate: (candidate.distance_m, candidate.flat_index))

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
        target_valid=target_valid,
        at_food=current_flat == creature.target_cell and current_flat in food_indices,
        at_bank=any(point[4] <= 1 for point in normalized_banks),
        food=tuple(food),
        bank_points=normalized_banks,
        exploration_cells=tuple(exploration),
    )
