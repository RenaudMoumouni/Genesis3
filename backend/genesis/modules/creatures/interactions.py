from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
from typing import Iterable

from genesis.modules.ecology import EcosystemSystem


@dataclass(frozen=True)
class FoodRequest:
    creature_id: str
    cell_index: int
    requested_kg: float

    def __post_init__(self) -> None:
        if not self.creature_id:
            raise ValueError("creature_id cannot be empty")
        if isinstance(self.cell_index, bool) or not isinstance(self.cell_index, int):
            raise ValueError("cell_index must be an integer")
        if self.cell_index < 0:
            raise ValueError("cell_index must be non-negative")
        if not math.isfinite(self.requested_kg) or self.requested_kg < 0:
            raise ValueError("requested_kg must be finite and non-negative")


def allocate_food(
    requests: Iterable[FoodRequest],
    available_kg: float,
) -> dict[str, float]:
    if not math.isfinite(available_kg) or available_kg < 0:
        raise ValueError("available_kg must be finite and non-negative")
    requested_by_id: dict[str, float] = defaultdict(float)
    for request in requests:
        requested_by_id[request.creature_id] += request.requested_kg
    ordered = sorted(requested_by_id.items())
    total = sum(requested for _, requested in ordered)
    fulfilled = min(total, available_kg)
    if total == 0:
        return {creature_id: 0.0 for creature_id, _ in ordered}

    allocations: dict[str, float] = {}
    remaining = fulfilled
    for index, (creature_id, requested) in enumerate(ordered):
        share = (
            remaining
            if index == len(ordered) - 1
            else fulfilled * requested / total
        )
        allocations[creature_id] = min(requested, share)
        remaining -= allocations[creature_id]
    return allocations


def resolve_food_requests(
    ecosystem: EcosystemSystem,
    requests: Iterable[FoodRequest],
    tick_count: int,
) -> dict[str, float]:
    grouped: dict[int, list[FoodRequest]] = defaultdict(list)
    for request in requests:
        grouped[request.cell_index].append(request)

    allocations_by_cell: dict[int, dict[str, float]] = {}
    requested_by_cell: dict[int, float] = {}
    for cell_index in sorted(grouped):
        available = float(ecosystem.grid.resource_kg.flat[cell_index])
        allocations = allocate_food(grouped[cell_index], available)
        allocations_by_cell[cell_index] = allocations
        requested_by_cell[cell_index] = sum(allocations.values())

    actual_by_cell = ecosystem.grid.consume_resources(requested_by_cell)
    result: dict[str, float] = defaultdict(float)
    for cell_index in sorted(allocations_by_cell):
        allocations = allocations_by_cell[cell_index]
        allocated = sum(allocations.values())
        scale = actual_by_cell.get(cell_index, 0) / allocated if allocated else 0
        for creature_id in sorted(allocations):
            result[creature_id] += allocations[creature_id] * scale
    if any(actual > 0 for actual in actual_by_cell.values()):
        ecosystem.refresh_consumption_statistics(tick_count)
    return dict(sorted(result.items()))
