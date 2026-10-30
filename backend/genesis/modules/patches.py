from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from genesis.modules.ecology import EcologyGrid


@dataclass(frozen=True)
class ResourcePatch:
    id: str
    cell_indices: tuple[int, ...]
    centroid_x: float
    centroid_z: float
    area_m2: float
    resource_kg: float
    condition: float


class ResourcePatchIndex:
    def __init__(self, grid: EcologyGrid):
        self.revision = -1
        self.patches: tuple[ResourcePatch, ...] = ()
        self._by_cell: dict[int, ResourcePatch] = {}
        self._geography = grid.geography
        self.rebuild(grid)

    def rebuild(self, grid: EcologyGrid) -> None:
        rows, columns = grid.geography.shape
        rich = (grid.resource_kg >= 10) & ~grid.geography.is_submerged
        visited = np.zeros_like(rich)
        patches: list[ResourcePatch] = []
        by_cell: dict[int, ResourcePatch] = {}
        for start in np.flatnonzero(rich.ravel()):
            row, column = divmod(int(start), columns)
            if visited[row, column]:
                continue
            stack = [(row, column)]
            visited[row, column] = True
            cells: list[int] = []
            while stack:
                current_row, current_column = stack.pop()
                cells.append(current_row * columns + current_column)
                for next_row, next_column in (
                    (current_row - 1, current_column), (current_row + 1, current_column),
                    (current_row, current_column - 1), (current_row, current_column + 1),
                ):
                    if (0 <= next_row < rows and 0 <= next_column < columns
                            and rich[next_row, next_column] and not visited[next_row, next_column]):
                        visited[next_row, next_column] = True
                        stack.append((next_row, next_column))
            cells.sort()
            cell_rows, cell_columns = np.divmod(cells, columns)
            patch = ResourcePatch(
                id=f"plant:{cells[0]}",
                cell_indices=tuple(cells),
                centroid_x=float(np.mean(grid.geography.x_centers[cell_columns])),
                centroid_z=float(np.mean(grid.geography.z_centers[cell_rows])),
                area_m2=len(cells) * grid.geography.cell_size_m ** 2,
                resource_kg=float(np.sum(grid.resource_kg.ravel()[cells])),
                condition=float(np.mean(grid.plant_condition.ravel()[cells])),
            )
            patches.append(patch)
            by_cell.update((cell, patch) for cell in cells)
        self.patches = tuple(patches)
        self._by_cell = by_cell
        self.revision = grid.vegetation_revision

    def patch_at(self, x: float, z: float) -> ResourcePatch | None:
        cell = self._geography.cell_for(x, z)
        if cell is None:
            return None
        return self._by_cell.get(self._geography.flat_index(*cell))

    def to_public_list(self) -> list[dict]:
        return [
            {
                "id": patch.id,
                "centroidX": patch.centroid_x,
                "centroidZ": patch.centroid_z,
                "areaM2": patch.area_m2,
                "resourceKg": patch.resource_kg,
                "condition": patch.condition,
            }
            for patch in self.patches
        ]
