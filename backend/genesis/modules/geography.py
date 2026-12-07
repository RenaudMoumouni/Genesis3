from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from numpy.typing import NDArray

Point2 = tuple[float, float]

AQUATIC = 0
RIPARIAN = 1
MEADOW = 2
WOODLAND = 3


@dataclass(frozen=True)
class TerrainBounds:
    min_x: float
    max_x: float
    min_z: float
    max_z: float


@dataclass(frozen=True)
class Shore:
    inner_width_m: float
    outer_width_m: float


@dataclass(frozen=True)
class WaterBody:
    id: str
    type: str
    contour: tuple[Point2, ...]
    surface_elevation_m: float
    max_depth_m: float
    shore: Shore


@dataclass(frozen=True)
class WaterDataset:
    version: int
    coordinate_system: dict[str, str]
    bounds: TerrainBounds
    water_bodies: tuple[WaterBody, ...]


@dataclass(frozen=True)
class GridGeography:
    cell_size_m: float
    bounds: TerrainBounds
    x_centers: NDArray[np.float64]
    z_centers: NDArray[np.float64]
    water_fraction: NDArray[np.float64]
    is_submerged: NDArray[np.bool_]
    water_body_index: NDArray[np.int16]
    signed_water_distance_m: NDArray[np.float64]
    shore_influence: NDArray[np.float64]
    biome_id: NDArray[np.uint8]
    base_fertility: NDArray[np.float64]

    @property
    def shape(self) -> tuple[int, int]:
        return self.is_submerged.shape

    def flat_index(self, row: int, column: int) -> int:
        rows, columns = self.shape
        if not (0 <= row < rows and 0 <= column < columns):
            raise IndexError("grid cell is outside terrain bounds")
        return row * columns + column

    def cell_for(self, x: float, z: float) -> tuple[int, int] | None:
        if not (self.bounds.min_x <= x < self.bounds.max_x
                and self.bounds.min_z <= z < self.bounds.max_z):
            return None
        column = int((x - self.bounds.min_x) // self.cell_size_m)
        row = int((z - self.bounds.min_z) // self.cell_size_m)
        return row, column


_DATASET_CACHE: dict[Path, WaterDataset] = {}
_GRID_CACHE: dict[tuple[int, TerrainBounds, tuple[WaterBody, ...], float], GridGeography] = {}


def load_water_dataset(path: Path) -> WaterDataset:
    resolved_path = Path(path).resolve()
    cached = _DATASET_CACHE.get(resolved_path)
    if cached is not None:
        return cached
    try:
        raw = json.loads(resolved_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot load water geography: {exc}") from exc
    if not isinstance(raw, dict) or raw.get("version") != 1:
        raise ValueError("Water geography must use schema version 1")

    coordinate_system = raw.get("coordinateSystem")
    if not isinstance(coordinate_system, dict):
        raise ValueError("Water geography requires a coordinate system")
    required_axes = ("units", "xAxis", "yAxis", "zAxis")
    if any(not isinstance(coordinate_system.get(key), str) for key in required_axes):
        raise ValueError("Water geography has an invalid coordinate system")

    bounds_raw = raw.get("terrainBounds")
    if not isinstance(bounds_raw, dict):
        raise ValueError("Water geography requires terrain bounds")
    try:
        bounds = TerrainBounds(
            min_x=_finite(bounds_raw["minX"]),
            max_x=_finite(bounds_raw["maxX"]),
            min_z=_finite(bounds_raw["minZ"]),
            max_z=_finite(bounds_raw["maxZ"]),
        )
    except (KeyError, TypeError) as exc:
        raise ValueError("Water geography has invalid terrain bounds") from exc
    if bounds.min_x >= bounds.max_x or bounds.min_z >= bounds.max_z:
        raise ValueError("Water geography has invalid terrain bounds")

    bodies_raw = raw.get("waterBodies")
    if not isinstance(bodies_raw, list) or not bodies_raw:
        raise ValueError("Water geography requires water bodies")
    bodies = tuple(_parse_body(value, index) for index, value in enumerate(bodies_raw))
    ids: set[str] = set()
    for body in bodies:
        if body.id in ids:
            raise ValueError(f"Duplicate water body id: {body.id}")
        ids.add(body.id)
        margin = body.shore.outer_width_m
        if any(
            x - margin < bounds.min_x or x + margin > bounds.max_x
            or z - margin < bounds.min_z or z + margin > bounds.max_z
            for x, z in body.contour
        ):
            raise ValueError(f"Water body {body.id} extends beyond terrain bounds")
    for index, body in enumerate(bodies):
        for other in bodies[index + 1:]:
            if _bodies_overlap(body, other):
                raise ValueError(f"Water body shores overlap: {body.id}, {other.id}")

    dataset = WaterDataset(
        version=1,
        coordinate_system={key: str(value) for key, value in coordinate_system.items()},
        bounds=bounds,
        water_bodies=bodies,
    )
    _DATASET_CACHE[resolved_path] = dataset
    return dataset


def build_grid_geography(
    dataset: WaterDataset,
    cell_size_m: float = 5.0,
    bounds: TerrainBounds | None = None,
) -> GridGeography:
    if not math.isfinite(cell_size_m) or cell_size_m <= 0:
        raise ValueError("cell_size_m must be finite and positive")
    world_bounds = bounds or dataset.bounds
    if (world_bounds.min_x > dataset.bounds.min_x or world_bounds.max_x < dataset.bounds.max_x
            or world_bounds.min_z > dataset.bounds.min_z or world_bounds.max_z < dataset.bounds.max_z):
        raise ValueError("world bounds must contain all configured water bodies")
    cache_key = (dataset.version, world_bounds, dataset.water_bodies, float(cell_size_m))
    cached = _GRID_CACHE.get(cache_key)
    if cached is not None:
        return cached
    width = world_bounds.max_x - world_bounds.min_x
    height = world_bounds.max_z - world_bounds.min_z
    columns = round(width / cell_size_m)
    rows = round(height / cell_size_m)
    if not math.isclose(columns * cell_size_m, width) or not math.isclose(rows * cell_size_m, height):
        raise ValueError("cell size must divide terrain bounds exactly")

    x_centers = world_bounds.min_x + (np.arange(columns, dtype=np.float64) + 0.5) * cell_size_m
    z_centers = world_bounds.min_z + (np.arange(rows, dtype=np.float64) + 0.5) * cell_size_m
    water_fraction = np.zeros((rows, columns), dtype=np.float64)
    is_submerged = np.zeros((rows, columns), dtype=np.bool_)
    body_index = np.full((rows, columns), -1, dtype=np.int16)
    signed_distance = np.empty((rows, columns), dtype=np.float64)
    shore_influence = np.zeros((rows, columns), dtype=np.float64)

    offsets = (np.arange(5, dtype=np.float64) + 0.5) * cell_size_m / 5
    for row, z in enumerate(z_centers):
        for column, x in enumerate(x_centers):
            distances = [signed_distance_to_contour(x, z, body.contour) for body in dataset.water_bodies]
            nearest_index = int(np.argmin(distances))
            signed_distance[row, column] = distances[nearest_index]
            for index, distance in enumerate(distances):
                if distance <= 0:
                    is_submerged[row, column] = True
                    body_index[row, column] = index
                    break
            if is_submerged[row, column]:
                shore_influence[row, column] = 1
            else:
                shore_influence[row, column] = max(
                    _smoothstep(1 - max(distance, 0) / body.shore.outer_width_m)
                    for distance, body in zip(distances, dataset.water_bodies, strict=True)
                )

            cell_min_x = world_bounds.min_x + column * cell_size_m
            cell_min_z = world_bounds.min_z + row * cell_size_m
            covered = 0
            for offset_x in offsets:
                for offset_z in offsets:
                    sample_x = cell_min_x + offset_x
                    sample_z = cell_min_z + offset_z
                    if any(point_in_polygon(sample_x, sample_z, body.contour) for body in dataset.water_bodies):
                        covered += 1
            water_fraction[row, column] = covered / 25

    xx, zz = np.meshgrid(x_centers, z_centers)
    variation = (np.sin(xx * 0.071 + zz * 0.037) + np.sin(xx * 0.019 - zz * 0.083)) * 0.125
    base_fertility = np.clip(0.6 + variation + 0.18 * shore_influence, 0, 1)
    biome_id = np.where(
        is_submerged,
        AQUATIC,
        np.where(shore_influence > 0, RIPARIAN, np.where(base_fertility >= 0.6, WOODLAND, MEADOW)),
    ).astype(np.uint8)

    arrays = (
        x_centers, z_centers, water_fraction, is_submerged, body_index,
        signed_distance, shore_influence, biome_id, base_fertility,
    )
    for array in arrays:
        array.flags.writeable = False

    grid = GridGeography(
        cell_size_m=cell_size_m,
        bounds=world_bounds,
        x_centers=x_centers,
        z_centers=z_centers,
        water_fraction=water_fraction,
        is_submerged=is_submerged,
        water_body_index=body_index,
        signed_water_distance_m=signed_distance,
        shore_influence=shore_influence,
        biome_id=biome_id,
        base_fertility=base_fertility,
    )
    _GRID_CACHE[cache_key] = grid
    return grid


def point_in_polygon(x: float, z: float, contour: Sequence[Point2]) -> bool:
    inside = False
    previous = contour[-1]
    for current in contour:
        xi, zi = current
        xj, zj = previous
        if _point_on_segment(x, z, xi, zi, xj, zj):
            return True
        if (zi > z) != (zj > z) and x < (xj - xi) * (z - zi) / (zj - zi) + xi:
            inside = not inside
        previous = current
    return inside


def signed_distance_to_contour(x: float, z: float, contour: Sequence[Point2]) -> float:
    distance = min(
        _distance_to_segment(x, z, *contour[index], *contour[(index + 1) % len(contour)])
        for index in range(len(contour))
    )
    if distance < 1e-9:
        return 0.0
    return -distance if point_in_polygon(x, z, contour) else distance


def _parse_body(value: Any, index: int) -> WaterBody:
    if not isinstance(value, dict):
        raise ValueError(f"Invalid water body at index {index}")
    identifier = value.get("id")
    if not isinstance(identifier, str) or not identifier:
        raise ValueError("Water body id is required")
    if value.get("type") not in ("lake", "pond"):
        raise ValueError(f"Invalid water type: {value.get('type')}")
    contour_raw = value.get("contour")
    if not isinstance(contour_raw, list) or len(contour_raw) < 3:
        raise ValueError(f"Water body {identifier} contour needs at least three vertices")
    try:
        contour = tuple((_finite(point[0]), _finite(point[1])) for point in contour_raw if len(point) == 2)
    except (TypeError, IndexError) as exc:
        raise ValueError(f"Water body {identifier} has invalid contour coordinates") from exc
    if len(contour) != len(contour_raw):
        raise ValueError(f"Water body {identifier} has invalid contour coordinates")
    if _self_intersects(contour):
        raise ValueError(f"Water body {identifier} contour self-intersects")
    if _polygon_area(contour) <= 1e-6:
        raise ValueError(f"Water body {identifier} contour has zero or clockwise area")
    shore_raw = value.get("shore")
    if not isinstance(shore_raw, dict):
        raise ValueError(f"Water body {identifier} has invalid shore widths")
    try:
        surface = _finite(value["surfaceElevationM"])
        depth = _finite(value["maxDepthM"])
        inner = _finite(shore_raw["innerWidthM"])
        outer = _finite(shore_raw["outerWidthM"])
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Water body {identifier} has invalid numeric values") from exc
    if depth <= 0 or inner <= 0 or outer <= 0:
        raise ValueError(f"Water body {identifier} has invalid depth or shore widths")
    return WaterBody(identifier, value["type"], contour, surface, depth, Shore(inner, outer))


def _finite(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected a finite number")
    return float(value)


def _polygon_area(contour: Sequence[Point2]) -> float:
    return sum(
        contour[index][0] * contour[(index + 1) % len(contour)][1]
        - contour[(index + 1) % len(contour)][0] * contour[index][1]
        for index in range(len(contour))
    ) / 2


def _self_intersects(contour: Sequence[Point2]) -> bool:
    for first in range(len(contour)):
        for second in range(first + 1, len(contour)):
            if first == second or (first + 1) % len(contour) == second or first == (second + 1) % len(contour):
                continue
            if _segments_intersect(
                contour[first], contour[(first + 1) % len(contour)],
                contour[second], contour[(second + 1) % len(contour)],
            ):
                return True
    return False


def _bodies_overlap(first: WaterBody, second: WaterBody) -> bool:
    if any(point_in_polygon(x, z, second.contour) for x, z in first.contour):
        return True
    if any(point_in_polygon(x, z, first.contour) for x, z in second.contour):
        return True
    for index in range(len(first.contour)):
        for other_index in range(len(second.contour)):
            if _segments_intersect(
                first.contour[index], first.contour[(index + 1) % len(first.contour)],
                second.contour[other_index], second.contour[(other_index + 1) % len(second.contour)],
            ):
                return True
    minimum = min(
        [abs(signed_distance_to_contour(x, z, second.contour)) for x, z in first.contour]
        + [abs(signed_distance_to_contour(x, z, first.contour)) for x, z in second.contour]
    )
    return minimum <= first.shore.outer_width_m + second.shore.outer_width_m


def _segments_intersect(a: Point2, b: Point2, c: Point2, d: Point2) -> bool:
    def orientation(p: Point2, q: Point2, r: Point2) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    ab_c = orientation(a, b, c)
    ab_d = orientation(a, b, d)
    cd_a = orientation(c, d, a)
    cd_b = orientation(c, d, b)
    if ab_c * ab_d < 0 and cd_a * cd_b < 0:
        return True
    epsilon = 1e-9
    return (
        abs(ab_c) < epsilon and _point_on_segment(*c, *a, *b)
        or abs(ab_d) < epsilon and _point_on_segment(*d, *a, *b)
        or abs(cd_a) < epsilon and _point_on_segment(*a, *c, *d)
        or abs(cd_b) < epsilon and _point_on_segment(*b, *c, *d)
    )


def _distance_to_segment(x: float, z: float, ax: float, az: float, bx: float, bz: float) -> float:
    dx = bx - ax
    dz = bz - az
    length_squared = dx * dx + dz * dz
    if length_squared == 0:
        return math.hypot(x - ax, z - az)
    factor = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / length_squared))
    return math.hypot(x - (ax + factor * dx), z - (az + factor * dz))


def _point_on_segment(
    x: float, z: float, ax: float, az: float, bx: float, bz: float,
) -> bool:
    return _distance_to_segment(x, z, ax, az, bx, bz) < 1e-9


def _smoothstep(value: float) -> float:
    bounded = max(0.0, min(1.0, value))
    return bounded * bounded * (3 - 2 * bounded)
