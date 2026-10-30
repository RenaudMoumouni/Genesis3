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
from genesis.modules.creatures.state import BehaviorState, CreatureState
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
            observation = build_observation(creature, ecosystem, self.bank_points)
            decision_due = (
                creature.decision_accumulator_ticks >= self.config.creature_decision_ticks
                or not observation.target_valid
            )
            if decision_due:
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

        allocations = resolve_food_requests(ecosystem, requests, tick_count)
        for creature_id, food_kg in allocations.items():
            creature = self.creatures[creature_id]
            creature.consumed_food_kg += food_kg
            advance_physiology(creature, Fraction(0), food_kg=food_kg)

        pose_changed = self._pose_signature() != pose_before
        status_changed = self._status_signature() != status_before
        if pose_changed:
            self.pose_revision += 1
        if status_changed:
            self.status_revision += 1
        if pose_changed or status_changed:
            self.revision += 1
        self.stats = self._statistics()

    def _apply_intent(
        self,
        creature: CreatureState,
        intent: CreatureIntent,
        tick_count: int,
    ) -> None:
        previous = creature.behavior
        behavior = BehaviorState(intent.kind.value)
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
        route = self.navigator.plan(
            (creature.x_m, creature.z_m),
            (intent.target_x_m, intent.target_z_m),
        )
        if route is None:
            self.failed_plans += 1
            creature.behavior = BehaviorState.IDLE
            self._clear_target(creature)
            return
        creature.path = route
        creature.waypoint_index = 0

    @staticmethod
    def _clear_target(creature: CreatureState) -> None:
        creature.target_kind = None
        creature.target_x_m = None
        creature.target_z_m = None
        creature.target_cell = None
        creature.path = ()
        creature.waypoint_index = 0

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
            "creatures": [asdict(creature) for creature in self.creatures.values()],
        }

    @classmethod
    def from_dict(cls, *args, **kwargs) -> CreatureSystem:
        raise NotImplementedError("Creature restoration is implemented with world saves")

    def to_public_snapshot(self) -> dict:
        return {"schema": 1, "revision": self.revision, "summary": asdict(self.stats)}


def _elapsed_seconds(value: Fraction) -> float:
    try:
        elapsed = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("elapsed_sim_seconds must be finite and non-negative") from exc
    if not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError("elapsed_sim_seconds must be finite and non-negative")
    return elapsed
