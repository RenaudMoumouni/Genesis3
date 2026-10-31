from __future__ import annotations

from dataclasses import asdict, dataclass
from fractions import Fraction
import math
import random

from genesis.modules.creatures.controller import (
    CreatureController,
    CreatureIntent,
    IntentKind,
    RuleBasedController,
)
from genesis.modules.creatures.interactions import FoodRequest, resolve_food_requests
from genesis.modules.creatures.navigation import (
    GridNavigator,
    advance_route,
    build_bank_access_points,
)
from genesis.modules.creatures.perception import build_observation
from genesis.modules.creatures.physiology import ROE_DEER_RATES, advance_physiology
from genesis.modules.creatures.state import BehaviorState, CreatureState, DeathCause
from genesis.modules.ecology import EcosystemSystem
from genesis.modules.geography import GridGeography, WaterDataset
from genesis.simulation.config import SimulationConfig


@dataclass(frozen=True)
class CreatureStats:
    revision: int
    population_count: int
    alive_count: int
    dead_count: int
    total_food_kg: float
    total_distance_m: float
    successful_drinks: int
    failed_plans: int
    stuck_detections: int
    behavior_seconds: dict[str, float]


_BEHAVIOR_BUCKET = {
    BehaviorState.EXPLORE: "exploration",
    BehaviorState.SEEK_FOOD: "travel",
    BehaviorState.SEEK_WATER: "travel",
    BehaviorState.EAT: "eating",
    BehaviorState.DRINK: "drinking",
    BehaviorState.REST: "resting",
    BehaviorState.IDLE: "idle",
}


class CreatureSystem:
    def __init__(
        self,
        seed: int,
        config: SimulationConfig,
        geography: GridGeography,
        water_dataset: WaterDataset,
        controller: CreatureController | None = None,
        ecosystem: EcosystemSystem | None = None,
    ):
        self.seed = seed
        self.config = config
        self.geography = geography
        self.water_dataset = water_dataset
        self.navigator = GridNavigator(geography, water_dataset)
        self.bank_points = build_bank_access_points(water_dataset, self.navigator)
        self.controller = controller or RuleBasedController()
        self.rng = random.Random(seed ^ 0xC0FFEE)
        self.initial_rng_state = self.rng.getstate()
        self.creatures: dict[str, CreatureState] = {}
        self.revision = 0
        self.pose_revision = 0
        self.status_revision = 0
        self.failed_plans = 0
        self.stuck_detections = 0
        source = ecosystem or EcosystemSystem(seed, config, geography)
        self._spawn(source)
        self.stats = self._statistics()

    def _spawn(self, ecosystem: EcosystemSystem) -> None:
        candidates = []
        rows, columns = self.geography.shape
        for row in range(rows):
            for column in range(columns):
                if ecosystem.grid.resource_kg[row, column] < 10:
                    continue
                flat_index = self.geography.flat_index(row, column)
                point = self.navigator.cell_waypoint(flat_index)
                if self.navigator.segment_is_walkable(point, point):
                    candidates.append(flat_index)
        if len(candidates) < self.config.creature_population:
            raise ValueError("Not enough resource-capable dry cells to spawn creatures")
        for number, flat_index in enumerate(
            self.rng.sample(candidates, self.config.creature_population),
            start=1,
        ):
            x_m, z_m = self.navigator.cell_waypoint(flat_index)
            identifier = f"herbivore-{number:04d}"
            self.creatures[identifier] = CreatureState(
                id=identifier,
                species_id="roe-deer",
                x_m=x_m,
                z_m=z_m,
                decision_accumulator_ticks=self.config.creature_decision_ticks,
            )

    def advance(
        self,
        elapsed_sim_seconds: Fraction,
        tick_count: int,
        ecosystem: EcosystemSystem,
    ) -> None:
        elapsed = _elapsed_seconds(elapsed_sim_seconds)
        pose_before = self._pose_signature()
        status_before = self._status_signature()
        requests: list[FoodRequest] = []
        for creature_id in sorted(self.creatures):
            creature = self.creatures[creature_id]
            if not creature.alive:
                continue
            decision_due = (
                creature.decision_accumulator_ticks >= self.config.creature_decision_ticks
                or not self._target_valid(creature, ecosystem)
            )
            if decision_due:
                observation = build_observation(creature, ecosystem, self.bank_points)
                self._apply_intent(
                    creature,
                    self.controller.decide(observation, self.rng),
                    tick_count,
                )
                creature.decision_accumulator_ticks = 0

            moved = 0.0
            if creature.behavior in {
                BehaviorState.EXPLORE,
                BehaviorState.SEEK_FOOD,
                BehaviorState.SEEK_WATER,
            }:
                movement = advance_route(creature, self.navigator, 0.025 * elapsed)
                moved = movement.moved_distance_m
                creature.speed_m_s = moved / elapsed if elapsed else 0
                if movement.needs_replan or movement.reached_end:
                    creature.decision_accumulator_ticks = self.config.creature_decision_ticks
            else:
                creature.speed_m_s = 0

            alive_before = creature.alive
            behavior = creature.behavior
            advance_physiology(
                creature,
                elapsed_sim_seconds,
                drinking=behavior is BehaviorState.DRINK,
            )
            if alive_before:
                bucket = _BEHAVIOR_BUCKET.get(behavior)
                if bucket is not None:
                    creature.behavior_seconds[bucket] = (
                        creature.behavior_seconds.get(bucket, 0.0) + elapsed
                    )
            if alive_before and not creature.alive:
                creature.death_tick = tick_count

            if behavior is BehaviorState.EAT and creature.alive and creature.target_cell is not None:
                requests.append(FoodRequest(
                    creature.id,
                    creature.target_cell,
                    ROE_DEER_RATES.eating_kg_per_hour * elapsed / 3_600,
                ))
            self._update_stuck(creature, moved, elapsed)
            creature.decision_accumulator_ticks += 1

        allocations = (
            resolve_food_requests(ecosystem, requests, tick_count)
            if requests
            else {}
        )
        for creature_id, food_kg in allocations.items():
            creature = self.creatures[creature_id]
            creature.consumed_food_kg += food_kg
            advance_physiology(creature, Fraction(0), food_kg=food_kg)

        pose_changed = self._pose_signature() != pose_before
        status_changed = self._status_signature() != status_before
        if pose_changed:
            self.pose_revision = tick_count
        if status_changed:
            self.status_revision = tick_count
        if pose_changed or status_changed:
            self.revision = tick_count
        self.stats = self._statistics()

    def _target_valid(
        self,
        creature: CreatureState,
        ecosystem: EcosystemSystem,
    ) -> bool:
        if creature.target_kind is None:
            return True
        if creature.target_kind in {"food", "explore"}:
            if creature.target_cell is None:
                return False
            cell_count = self.geography.shape[0] * self.geography.shape[1]
            if not 0 <= creature.target_cell < cell_count:
                return False
            return (
                creature.target_kind == "explore"
                or ecosystem.grid.resource_kg.flat[creature.target_cell] > 0
            )
        if creature.target_kind == "water":
            return any(
                creature.target_x_m == point.x_m and creature.target_z_m == point.z_m
                for point in self.bank_points
            )
        return False

    def _apply_intent(
        self,
        creature: CreatureState,
        intent: CreatureIntent,
        tick_count: int,
    ) -> None:
        previous = creature.behavior
        behavior = BehaviorState(intent.kind.value)
        if (
            previous is behavior
            and behavior in {
                BehaviorState.EXPLORE,
                BehaviorState.SEEK_FOOD,
                BehaviorState.SEEK_WATER,
            }
            and creature.target_cell == intent.target_cell
            and creature.target_x_m == intent.target_x_m
            and creature.target_z_m == intent.target_z_m
            and (
                creature.waypoint_index < len(creature.path)
                or intent.target_x_m is not None
                and intent.target_z_m is not None
                and math.hypot(
                    creature.x_m - intent.target_x_m,
                    creature.z_m - intent.target_z_m,
                ) > 1e-12
            )
        ):
            return
        creature.behavior = behavior
        if previous is not behavior:
            creature.state_entry_tick = tick_count
        if behavior in {BehaviorState.IDLE, BehaviorState.REST}:
            self._clear_target(creature)
            return
        if behavior in {BehaviorState.EAT, BehaviorState.DRINK}:
            creature.path = ()
            creature.waypoint_index = 0
            if behavior is BehaviorState.DRINK and previous is not BehaviorState.DRINK:
                creature.successful_drinks += 1
            return

        creature.target_kind = {
            BehaviorState.EXPLORE: "explore",
            BehaviorState.SEEK_FOOD: "food",
            BehaviorState.SEEK_WATER: "water",
        }[behavior]
        creature.target_cell = intent.target_cell
        creature.target_x_m = intent.target_x_m
        creature.target_z_m = intent.target_z_m
        if intent.target_x_m is None or intent.target_z_m is None:
            self.failed_plans += 1
            creature.behavior = BehaviorState.IDLE
            self._clear_target(creature)
            return
        start = (creature.x_m, creature.z_m)
        target = (intent.target_x_m, intent.target_z_m)
        route = (
            ()
            if self.navigator.segment_is_walkable(start, target)
            else self.navigator.plan(start, target)
        )
        if route is None:
            self.failed_plans += 1
            creature.behavior = BehaviorState.IDLE
            self._clear_target(creature)
            return
        creature.path = route
        creature.waypoint_index = 0
        creature.route_validated = False

    @staticmethod
    def _clear_target(creature: CreatureState) -> None:
        creature.target_kind = None
        creature.target_x_m = None
        creature.target_z_m = None
        creature.target_cell = None
        creature.path = ()
        creature.waypoint_index = 0
        creature.route_validated = False

    def _update_stuck(self, creature: CreatureState, moved: float, elapsed: float) -> None:
        if creature.behavior in {
            BehaviorState.EXPLORE,
            BehaviorState.SEEK_FOOD,
            BehaviorState.SEEK_WATER,
        } and moved <= 1e-12 and creature.alive:
            creature.no_progress_seconds += elapsed
            if creature.no_progress_seconds > 21_600 and not creature.stuck_reported:
                creature.stuck_reported = True
                self.stuck_detections += 1
        else:
            creature.no_progress_seconds = 0
            creature.stuck_reported = False

    def _statistics(self) -> CreatureStats:
        behavior_seconds: dict[str, float] = {}
        for creature in self.creatures.values():
            for name, seconds in creature.behavior_seconds.items():
                behavior_seconds[name] = behavior_seconds.get(name, 0.0) + seconds
        alive = sum(creature.alive for creature in self.creatures.values())
        return CreatureStats(
            revision=self.revision,
            population_count=len(self.creatures),
            alive_count=alive,
            dead_count=len(self.creatures) - alive,
            total_food_kg=sum(creature.consumed_food_kg for creature in self.creatures.values()),
            total_distance_m=sum(creature.distance_traveled_m for creature in self.creatures.values()),
            successful_drinks=sum(creature.successful_drinks for creature in self.creatures.values()),
            failed_plans=self.failed_plans,
            stuck_detections=self.stuck_detections,
            behavior_seconds=behavior_seconds,
        )

    def _pose_signature(self) -> tuple:
        return tuple(
            (
                creature.id,
                creature.x_m,
                creature.z_m,
                creature.heading_rad,
                creature.speed_m_s,
                creature.behavior,
                creature.alive,
                creature.death_tick,
            )
            for creature in self.creatures.values()
        )

    def _status_signature(self) -> tuple:
        return tuple(
            (
                creature.id,
                creature.energy,
                creature.hydration,
                creature.stamina,
                creature.health,
                creature.consumed_food_kg,
                creature.distance_traveled_m,
                creature.successful_drinks,
            )
            for creature in self.creatures.values()
        )

    def to_dict(self) -> dict:
        return {
            "schema": 1,
            "revision": self.revision,
            "pose_revision": self.pose_revision,
            "status_revision": self.status_revision,
            "rng_state": _json_rng_state(self.rng.getstate()),
            "failed_plans": self.failed_plans,
            "stuck_detections": self.stuck_detections,
            "stats": asdict(self.stats),
            "creatures": [_creature_dict(creature) for creature in self.creatures.values()],
        }

    @classmethod
    def from_dict(
        cls,
        data: dict,
        seed: int,
        config: SimulationConfig,
        geography: GridGeography,
        water_dataset: WaterDataset,
        controller: CreatureController | None = None,
    ) -> CreatureSystem:
        if not isinstance(data, dict) or data.get("schema") != 1:
            raise ValueError("Unsupported creature system schema")
        system = cls.__new__(cls)
        system.seed = seed
        system.config = config
        system.geography = geography
        system.water_dataset = water_dataset
        system.navigator = GridNavigator(geography, water_dataset)
        system.bank_points = build_bank_access_points(water_dataset, system.navigator)
        system.controller = controller or RuleBasedController()
        system.rng = random.Random(seed ^ 0xC0FFEE)
        system.initial_rng_state = system.rng.getstate()
        try:
            system.rng.setstate(_tuple_rng_state(data["rng_state"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Invalid creature RNG state") from exc
        system.revision = _non_negative_int(data.get("revision"), "revision")
        system.pose_revision = _non_negative_int(data.get("pose_revision"), "pose_revision")
        system.status_revision = _non_negative_int(data.get("status_revision"), "status_revision")
        system.failed_plans = _non_negative_int(data.get("failed_plans"), "failed_plans")
        system.stuck_detections = _non_negative_int(
            data.get("stuck_detections"),
            "stuck_detections",
        )
        raw_creatures = data.get("creatures")
        if not isinstance(raw_creatures, list) or len(raw_creatures) != config.creature_population:
            raise ValueError("Creature roster does not match configured population")
        system.creatures = {}
        for raw in raw_creatures:
            creature = _creature_from_dict(raw, system.navigator)
            if creature.id in system.creatures:
                raise ValueError(f"Duplicate creature id: {creature.id}")
            system.creatures[creature.id] = creature
        expected_ids = [
            f"herbivore-{index:04d}"
            for index in range(1, config.creature_population + 1)
        ]
        if list(system.creatures) != expected_ids:
            raise ValueError("Creature IDs or ordering are invalid")
        system.stats = system._statistics()
        if asdict(system.stats) != data.get("stats"):
            raise ValueError("Creature statistics do not match authoritative records")
        return system

    def to_public_snapshot(
        self,
        tick_count: int,
        include_static: bool = False,
        include_poses: bool = False,
        include_status: bool = False,
    ) -> dict:
        snapshot = {
            "schema": 1,
            "revision": self.revision,
            "poseRevision": self.pose_revision,
            "statusRevision": self.status_revision,
        }
        if include_static:
            snapshot["species"] = [{"id": "roe-deer", "displayName": "Roe Deer"}]
        if include_poses:
            snapshot["poses"] = {
                "revision": self.pose_revision,
                "tickCount": tick_count,
                "items": [
                    {
                        "id": creature.id,
                        "xM": creature.x_m,
                        "zM": creature.z_m,
                        "headingRad": creature.heading_rad,
                        "speedMS": creature.speed_m_s,
                        "behavior": creature.behavior.value,
                        "alive": creature.alive,
                        "deathTick": creature.death_tick,
                    }
                    for creature in self.creatures.values()
                ],
            }
        if include_status:
            snapshot["status"] = {
                "revision": self.status_revision,
                "tickCount": tick_count,
                "items": [
                    {
                        "id": creature.id,
                        "energy": creature.energy,
                        "hydration": creature.hydration,
                        "stamina": creature.stamina,
                        "health": creature.health,
                        "hunger": creature.hunger,
                        "thirst": creature.thirst,
                        "consumedFoodKg": creature.consumed_food_kg,
                        "deathCause": (
                            creature.death_cause.value if creature.death_cause else None
                        ),
                    }
                    for creature in self.creatures.values()
                ],
            }
            snapshot["summary"] = _camelized_stats(self.stats)
        return snapshot


def _elapsed_seconds(value: Fraction) -> float:
    try:
        elapsed = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("elapsed_sim_seconds must be finite and non-negative") from exc
    if not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError("elapsed_sim_seconds must be finite and non-negative")
    return elapsed


def _camelized_stats(stats: CreatureStats) -> dict:
    return {
        "revision": stats.revision,
        "populationCount": stats.population_count,
        "aliveCount": stats.alive_count,
        "deadCount": stats.dead_count,
        "totalFoodKg": stats.total_food_kg,
        "totalDistanceM": stats.total_distance_m,
        "successfulDrinks": stats.successful_drinks,
        "failedPlans": stats.failed_plans,
        "stuckDetections": stats.stuck_detections,
        "behaviorSeconds": stats.behavior_seconds,
    }


def _creature_dict(creature: CreatureState) -> dict:
    return {
        "id": creature.id,
        "species_id": creature.species_id,
        "x_m": creature.x_m,
        "z_m": creature.z_m,
        "heading_rad": creature.heading_rad,
        "speed_m_s": creature.speed_m_s,
        "behavior": creature.behavior.value,
        "energy": creature.energy,
        "hydration": creature.hydration,
        "stamina": creature.stamina,
        "health": creature.health,
        "target_kind": creature.target_kind,
        "target_x_m": creature.target_x_m,
        "target_z_m": creature.target_z_m,
        "target_cell": creature.target_cell,
        "path": list(creature.path),
        "waypoint_index": creature.waypoint_index,
        "route_validated": creature.route_validated,
        "decision_accumulator_ticks": creature.decision_accumulator_ticks,
        "state_entry_tick": creature.state_entry_tick,
        "alive": creature.alive,
        "death_tick": creature.death_tick,
        "death_cause": creature.death_cause.value if creature.death_cause else None,
        "consumed_food_kg": creature.consumed_food_kg,
        "distance_traveled_m": creature.distance_traveled_m,
        "successful_drinks": creature.successful_drinks,
        "behavior_seconds": dict(sorted(creature.behavior_seconds.items())),
        "no_progress_seconds": creature.no_progress_seconds,
        "stuck_reported": creature.stuck_reported,
    }


def _creature_from_dict(data: object, navigator: GridNavigator) -> CreatureState:
    if not isinstance(data, dict):
        raise ValueError("Invalid creature record")
    try:
        behavior = BehaviorState(data["behavior"])
        death_cause = DeathCause(data["death_cause"]) if data.get("death_cause") else None
        path_raw = data["path"]
        if not isinstance(path_raw, list):
            raise ValueError("Creature path must be a list")
        path = tuple(_cell_index(value, navigator, "path") for value in path_raw)
        target_cell = (
            _cell_index(data["target_cell"], navigator, "target_cell")
            if data.get("target_cell") is not None
            else None
        )
        behavior_seconds_raw = data["behavior_seconds"]
        if not isinstance(behavior_seconds_raw, dict):
            raise ValueError("Invalid behavior telemetry")
        behavior_seconds = {
            str(name): _non_negative_float(value, f"behavior_seconds.{name}")
            for name, value in behavior_seconds_raw.items()
        }
        creature = CreatureState(
            id=data["id"],
            species_id=data["species_id"],
            x_m=data["x_m"],
            z_m=data["z_m"],
            heading_rad=data["heading_rad"],
            speed_m_s=data["speed_m_s"],
            behavior=behavior,
            energy=data["energy"],
            hydration=data["hydration"],
            stamina=data["stamina"],
            health=data["health"],
            target_kind=data.get("target_kind"),
            target_x_m=_optional_finite(data.get("target_x_m"), "target_x_m"),
            target_z_m=_optional_finite(data.get("target_z_m"), "target_z_m"),
            target_cell=target_cell,
            path=path,
            waypoint_index=_non_negative_int(data["waypoint_index"], "waypoint_index"),
            route_validated=_strict_bool(data["route_validated"], "route_validated"),
            decision_accumulator_ticks=_non_negative_int(
                data["decision_accumulator_ticks"],
                "decision_accumulator_ticks",
            ),
            state_entry_tick=_non_negative_int(data["state_entry_tick"], "state_entry_tick"),
            alive=_strict_bool(data["alive"], "alive"),
            death_tick=(
                _non_negative_int(data["death_tick"], "death_tick")
                if data.get("death_tick") is not None
                else None
            ),
            death_cause=death_cause,
            consumed_food_kg=_non_negative_float(data["consumed_food_kg"], "consumed_food_kg"),
            distance_traveled_m=_non_negative_float(
                data["distance_traveled_m"],
                "distance_traveled_m",
            ),
            successful_drinks=_non_negative_int(data["successful_drinks"], "successful_drinks"),
            behavior_seconds=behavior_seconds,
            no_progress_seconds=_non_negative_float(
                data["no_progress_seconds"],
                "no_progress_seconds",
            ),
            stuck_reported=_strict_bool(data["stuck_reported"], "stuck_reported"),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Invalid creature record") from exc
    if creature.speed_m_s < 0 or creature.waypoint_index > len(creature.path):
        raise ValueError("Invalid creature movement state")
    if (creature.target_x_m is None) != (creature.target_z_m is None):
        raise ValueError("Creature target coordinates must be paired")
    if not navigator._point_in_bounds((creature.x_m, creature.z_m)):
        raise ValueError("Creature position is outside terrain bounds")
    if creature.alive and not navigator.segment_is_walkable(
        (creature.x_m, creature.z_m),
        (creature.x_m, creature.z_m),
    ):
        raise ValueError("Living creature position is aquatic")
    if creature.target_x_m is not None and not navigator._point_in_bounds(
        (creature.target_x_m, creature.target_z_m),
    ):
        raise ValueError("Creature target is outside terrain bounds")
    for first, second in zip(creature.path, creature.path[1:]):
        if not navigator.segment_is_walkable(
            navigator.cell_waypoint(first),
            navigator.cell_waypoint(second),
        ):
            raise ValueError("Creature path crosses invalid terrain")
    if creature.alive:
        if creature.health == 0 or creature.behavior is BehaviorState.DEAD:
            raise ValueError("Living creature has a terminal state")
        if creature.death_tick is not None or creature.death_cause is not None:
            raise ValueError("Living creature has death metadata")
    elif (
        creature.health != 0
        or creature.behavior is not BehaviorState.DEAD
        or creature.death_tick is None
        or creature.death_cause is None
    ):
        raise ValueError("Dead creature state is incomplete")
    return creature


def _cell_index(value: object, navigator: GridNavigator, name: str) -> int:
    index = _non_negative_int(value, name)
    cell_count = navigator.geography.shape[0] * navigator.geography.shape[1]
    if index >= cell_count:
        raise ValueError(f"{name} is outside the ecology grid")
    return index


def _non_negative_int(value: object, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")
    return value


def _non_negative_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite and non-negative")
    result = float(value)
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return result


def _optional_finite(value: object, name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _strict_bool(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a boolean")
    return value


def _json_rng_state(value: object) -> object:
    if isinstance(value, tuple):
        return [_json_rng_state(item) for item in value]
    return value


def _tuple_rng_state(value: object) -> tuple:
    if not isinstance(value, (list, tuple)):
        raise ValueError("RNG state must be a sequence")
    return tuple(
        _tuple_rng_state(item) if isinstance(item, (list, tuple)) else item
        for item in value
    )
