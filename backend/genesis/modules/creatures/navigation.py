from __future__ import annotations

import heapq
import math
from dataclasses import dataclass

from genesis.modules.creatures.state import CreatureState
from genesis.modules.geography import (
    GridGeography,
    Point2,
    WaterDataset,
    signed_distance_to_contour,
)


_NEIGHBORS = (
    (-1, 0),
    (0, -1),
    (0, 1),
    (1, 0),
    (-1, -1),
    (-1, 1),
    (1, -1),
    (1, 1),
)

_EDGE_WALKABILITY_CACHE: dict[
    tuple[int, tuple, float],
    dict[tuple[int, int], bool],
] = {}


@dataclass(frozen=True)
class BankAccessPoint:
    water_body_id: str
    x_m: float
    z_m: float
    cell_index: int


@dataclass(frozen=True)
class MovementResult:
    moved_distance_m: float
    remaining_distance_m: float
    reached_end: bool
    needs_replan: bool


class GridNavigator:
    def __init__(
        self,
        geography: GridGeography,
        water: WaterDataset,
        clearance_m: float = 0.35,
    ):
        if not math.isfinite(clearance_m) or clearance_m < 0:
            raise ValueError("clearance_m must be finite and non-negative")
        self.geography = geography
        self.water = water
        self.clearance_m = clearance_m
        cache_key = (id(geography), water.water_bodies, clearance_m)
        self._edge_walkability = _EDGE_WALKABILITY_CACHE.setdefault(cache_key, {})

    def cell_waypoint(self, flat_index: int) -> Point2:
        rows, columns = self.geography.shape
        if isinstance(flat_index, bool) or not isinstance(flat_index, int):
            raise ValueError("flat_index must be an integer")
        row, column = divmod(flat_index, columns)
        if not 0 <= row < rows:
            raise IndexError("grid cell is outside terrain bounds")
        return (
            float(self.geography.x_centers[column]),
            float(self.geography.z_centers[row]),
        )

    def segment_is_walkable(self, start: Point2, end: Point2) -> bool:
        if not self._point_in_bounds(start) or not self._point_in_bounds(end):
            return False
        for body in self.water.water_bodies:
            if (
                signed_distance_to_contour(*start, body.contour) < self.clearance_m
                or signed_distance_to_contour(*end, body.contour) < self.clearance_m
            ):
                return False
            for index, edge_start in enumerate(body.contour):
                edge_end = body.contour[(index + 1) % len(body.contour)]
                if _segments_intersect(start, end, edge_start, edge_end):
                    return False
                if _segment_distance(start, end, edge_start, edge_end) < self.clearance_m:
                    return False
        return True

    def plan(self, start: Point2, goal: Point2) -> tuple[int, ...] | None:
        start_cell = self.geography.cell_for(*start)
        goal_cell = self.geography.cell_for(*goal)
        if start_cell is None or goal_cell is None:
            return None
        if not self.segment_is_walkable(start, start) or not self.segment_is_walkable(goal, goal):
            return None

        start_index = self.geography.flat_index(*start_cell)
        goal_index = self.geography.flat_index(*goal_cell)
        start_waypoint = self.cell_waypoint(start_index)
        goal_waypoint = self.cell_waypoint(goal_index)
        if (
            not self.segment_is_walkable(start, start_waypoint)
            or not self.segment_is_walkable(goal_waypoint, goal)
        ):
            return None
        if start_index == goal_index:
            return (start_index,) if self.segment_is_walkable(start, goal) else None

        costs = {start_index: 0.0}
        parents: dict[int, int] = {}
        start_h = _distance(start_waypoint, goal_waypoint)
        open_set = [(start_h, start_h, start_index)]
        closed: set[int] = set()
        while open_set:
            _, _, current = heapq.heappop(open_set)
            if current in closed:
                continue
            if current == goal_index:
                return _reconstruct(parents, current)
            closed.add(current)
            current_row, current_column = divmod(current, self.geography.shape[1])
            current_point = self.cell_waypoint(current)
            for row_offset, column_offset in _NEIGHBORS:
                row = current_row + row_offset
                column = current_column + column_offset
                if not self._cell_in_bounds(row, column):
                    continue
                neighbor = self.geography.flat_index(row, column)
                if neighbor in closed or self.geography.is_submerged[row, column]:
                    continue
                if row_offset and column_offset and not self._diagonal_is_open(
                    current_row,
                    current_column,
                    row_offset,
                    column_offset,
                ):
                    continue
                neighbor_point = self.cell_waypoint(neighbor)
                if not self._grid_edge_is_walkable(
                    current,
                    neighbor,
                    current_point,
                    neighbor_point,
                ):
                    continue
                step = math.hypot(row_offset, column_offset)
                step *= 1 + float(self.geography.water_fraction[row, column])
                candidate_cost = costs[current] + step
                if candidate_cost >= costs.get(neighbor, math.inf):
                    continue
                costs[neighbor] = candidate_cost
                parents[neighbor] = current
                heuristic = _distance(neighbor_point, goal_waypoint) / self.geography.cell_size_m
                heapq.heappush(open_set, (candidate_cost + heuristic, heuristic, neighbor))
        return None

    def _grid_edge_is_walkable(
        self,
        first_index: int,
        second_index: int,
        first: Point2,
        second: Point2,
    ) -> bool:
        key = (min(first_index, second_index), max(first_index, second_index))
        result = self._edge_walkability.get(key)
        if result is None:
            result = self.segment_is_walkable(first, second)
            self._edge_walkability[key] = result
        return result

    def _diagonal_is_open(
        self,
        row: int,
        column: int,
        row_offset: int,
        column_offset: int,
    ) -> bool:
        first = (row + row_offset, column)
        second = (row, column + column_offset)
        if self.geography.is_submerged[first] or self.geography.is_submerged[second]:
            return False
        current = self.cell_waypoint(self.geography.flat_index(row, column))
        return (
            self._grid_edge_is_walkable(
                self.geography.flat_index(row, column),
                self.geography.flat_index(*first),
                current,
                self.cell_waypoint(self.geography.flat_index(*first)),
            )
            and self._grid_edge_is_walkable(
                self.geography.flat_index(row, column),
                self.geography.flat_index(*second),
                current,
                self.cell_waypoint(self.geography.flat_index(*second)),
            )
        )

    def _cell_in_bounds(self, row: int, column: int) -> bool:
        rows, columns = self.geography.shape
        return 0 <= row < rows and 0 <= column < columns

    def _point_in_bounds(self, point: Point2) -> bool:
        x_m, z_m = point
        bounds = self.geography.bounds
        return (
            math.isfinite(x_m)
            and math.isfinite(z_m)
            and bounds.min_x <= x_m < bounds.max_x
            and bounds.min_z <= z_m < bounds.max_z
        )


def build_bank_access_points(
    dataset: WaterDataset,
    navigator: GridNavigator,
    sample_interval_m: float = 5.0,
    offset_m: float = 0.75,
) -> tuple[BankAccessPoint, ...]:
    if not math.isfinite(sample_interval_m) or sample_interval_m <= 0:
        raise ValueError("sample_interval_m must be finite and positive")
    if not math.isfinite(offset_m) or offset_m <= navigator.clearance_m:
        raise ValueError("offset_m must exceed the navigation clearance")
    points: list[BankAccessPoint] = []
    seen: set[tuple[str, float, float]] = set()
    for body in dataset.water_bodies:
        for index, start in enumerate(body.contour):
            end = body.contour[(index + 1) % len(body.contour)]
            dx = end[0] - start[0]
            dz = end[1] - start[1]
            length = math.hypot(dx, dz)
            sample_count = max(1, math.ceil(length / sample_interval_m))
            for sample in range(sample_count):
                factor = (sample + 0.5) / sample_count
                x_m = start[0] + factor * dx + offset_m * dz / length
                z_m = start[1] + factor * dz - offset_m * dx / length
                key = (body.id, round(x_m, 6), round(z_m, 6))
                if key in seen or any(
                    signed_distance_to_contour(x_m, z_m, other.contour)
                    < navigator.clearance_m
                    for other in dataset.water_bodies
                ):
                    continue
                cell = navigator.geography.cell_for(x_m, z_m)
                if cell is None:
                    continue
                cell_index = navigator.geography.flat_index(*cell)
                if not navigator.segment_is_walkable(
                    navigator.cell_waypoint(cell_index),
                    (x_m, z_m),
                ):
                    continue
                seen.add(key)
                points.append(BankAccessPoint(body.id, x_m, z_m, cell_index))
    return tuple(points)


def advance_route(
    creature: CreatureState,
    navigator: GridNavigator,
    distance_m: float,
) -> MovementResult:
    if not math.isfinite(distance_m) or distance_m < 0:
        raise ValueError("distance_m must be finite and non-negative")
    if not creature.alive:
        return MovementResult(0, distance_m, True, False)
    if not creature.route_validated:
        if not _remaining_route_is_walkable(creature, navigator):
            creature.path = ()
            creature.waypoint_index = 0
            return MovementResult(0, distance_m, False, True)
        creature.route_validated = True
    remaining = distance_m
    moved = 0.0
    while True:
        waypoint = _next_route_point(creature, navigator)
        if waypoint is None:
            break
        start = (creature.x_m, creature.z_m)
        waypoint_distance = _distance(start, waypoint)
        if waypoint_distance <= 1e-12:
            if creature.waypoint_index < len(creature.path):
                creature.waypoint_index += 1
                continue
            break
        step = min(remaining, waypoint_distance)
        ratio = step / waypoint_distance
        creature.x_m += (waypoint[0] - creature.x_m) * ratio
        creature.z_m += (waypoint[1] - creature.z_m) * ratio
        creature.heading_rad = math.atan2(waypoint[0] - start[0], waypoint[1] - start[1])
        creature.distance_traveled_m += step
        moved += step
        remaining -= step
        if step == waypoint_distance:
            creature.x_m, creature.z_m = waypoint
            if creature.waypoint_index < len(creature.path):
                creature.waypoint_index += 1
            else:
                break
        if remaining <= 1e-12:
            remaining = 0.0
            break
    return MovementResult(
        moved_distance_m=moved,
        remaining_distance_m=remaining,
        reached_end=_next_route_point(creature, navigator) is None,
        needs_replan=False,
    )


def _remaining_route_is_walkable(
    creature: CreatureState,
    navigator: GridNavigator,
) -> bool:
    points = [(creature.x_m, creature.z_m)]
    try:
        points.extend(
            navigator.cell_waypoint(index)
            for index in creature.path[creature.waypoint_index:]
        )
    except (IndexError, ValueError):
        return False
    if creature.target_x_m is not None and creature.target_z_m is not None:
        target = (creature.target_x_m, creature.target_z_m)
        if not points or _distance(points[-1], target) > 1e-12:
            points.append(target)
    return all(
        navigator.segment_is_walkable(first, second)
        for first, second in zip(points, points[1:])
    )


def _next_route_point(
    creature: CreatureState,
    navigator: GridNavigator,
) -> Point2 | None:
    if creature.waypoint_index < len(creature.path):
        try:
            return navigator.cell_waypoint(creature.path[creature.waypoint_index])
        except (IndexError, ValueError):
            return None
    if creature.target_x_m is None or creature.target_z_m is None:
        return None
    target = (creature.target_x_m, creature.target_z_m)
    return target if _distance((creature.x_m, creature.z_m), target) > 1e-12 else None


def _reconstruct(parents: dict[int, int], current: int) -> tuple[int, ...]:
    path = [current]
    while current in parents:
        current = parents[current]
        path.append(current)
    path.reverse()
    return tuple(path)


def _distance(first: Point2, second: Point2) -> float:
    return math.hypot(second[0] - first[0], second[1] - first[1])


def _segment_distance(a: Point2, b: Point2, c: Point2, d: Point2) -> float:
    return min(
        _point_segment_distance(*a, *c, *d),
        _point_segment_distance(*b, *c, *d),
        _point_segment_distance(*c, *a, *b),
        _point_segment_distance(*d, *a, *b),
    )


def _point_segment_distance(
    x: float,
    z: float,
    ax: float,
    az: float,
    bx: float,
    bz: float,
) -> float:
    dx = bx - ax
    dz = bz - az
    length_squared = dx * dx + dz * dz
    if length_squared == 0:
        return math.hypot(x - ax, z - az)
    factor = max(0.0, min(1.0, ((x - ax) * dx + (z - az) * dz) / length_squared))
    return math.hypot(x - ax - factor * dx, z - az - factor * dz)


def _segments_intersect(a: Point2, b: Point2, c: Point2, d: Point2) -> bool:
    def orientation(p: Point2, q: Point2, r: Point2) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    values = (
        orientation(a, b, c),
        orientation(a, b, d),
        orientation(c, d, a),
        orientation(c, d, b),
    )
    if values[0] * values[1] < 0 and values[2] * values[3] < 0:
        return True
    epsilon = 1e-9
    return (
        abs(values[0]) < epsilon and _point_segment_distance(*c, *a, *b) < epsilon
        or abs(values[1]) < epsilon and _point_segment_distance(*d, *a, *b) < epsilon
        or abs(values[2]) < epsilon and _point_segment_distance(*a, *c, *d) < epsilon
        or abs(values[3]) < epsilon and _point_segment_distance(*b, *c, *d) < epsilon
    )
