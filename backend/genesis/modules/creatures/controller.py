from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import random
from typing import Protocol

from genesis.modules.creatures.perception import CreatureObservation
from genesis.modules.creatures.state import BehaviorState


class IntentKind(str, Enum):
    IDLE = "idle"
    EXPLORE = "explore"
    SEEK_FOOD = "seek_food"
    EAT = "eat"
    SEEK_WATER = "seek_water"
    DRINK = "drink"
    REST = "rest"


@dataclass(frozen=True)
class CreatureIntent:
    kind: IntentKind
    target_cell: int | None = None
    target_x_m: float | None = None
    target_z_m: float | None = None


class CreatureController(Protocol):
    def decide(
        self,
        observation: CreatureObservation,
        rng: random.Random,
    ) -> CreatureIntent: ...


class RuleBasedController:
    def decide(
        self,
        observation: CreatureObservation,
        rng: random.Random,
    ) -> CreatureIntent:
        if not observation.alive or observation.health == 0:
            return CreatureIntent(IntentKind.IDLE)

        continuing_water = observation.behavior in {
            BehaviorState.SEEK_WATER,
            BehaviorState.DRINK,
        } and observation.hydration < 0.85
        continuing_food = observation.behavior in {
            BehaviorState.SEEK_FOOD,
            BehaviorState.EAT,
        } and observation.energy < 0.80
        if observation.at_bank and observation.hydration < 0.85:
            return CreatureIntent(IntentKind.DRINK)
        if observation.at_food and observation.energy < 0.80:
            return CreatureIntent(IntentKind.EAT, target_cell=observation.target_cell)
        if observation.hydration < 0.35 or continuing_water:
            if (
                observation.target_valid
                and observation.target_kind == "water"
                and observation.target_x_m is not None
                and observation.target_z_m is not None
            ):
                return CreatureIntent(
                    IntentKind.SEEK_WATER,
                    observation.target_cell,
                    observation.target_x_m,
                    observation.target_z_m,
                )
            if observation.bank_points:
                _, x_m, z_m, cell_index, _ = observation.bank_points[0]
                return CreatureIntent(IntentKind.SEEK_WATER, cell_index, x_m, z_m)
            return CreatureIntent(IntentKind.IDLE)
        if observation.energy < 0.40 or continuing_food:
            current_food = next(
                (
                    candidate
                    for candidate in observation.food
                    if candidate.flat_index == observation.target_cell
                ),
                None,
            )
            if observation.target_valid and current_food is not None:
                return CreatureIntent(
                    IntentKind.SEEK_FOOD,
                    current_food.flat_index,
                    current_food.x_m,
                    current_food.z_m,
                )
            if observation.food:
                target = observation.food[0]
                return CreatureIntent(
                    IntentKind.SEEK_FOOD,
                    target.flat_index,
                    target.x_m,
                    target.z_m,
                )
            return self._explore(observation, rng)
        if (
            observation.stamina < 0.25
            or observation.behavior is BehaviorState.REST
            and observation.stamina < 0.75
        ):
            return CreatureIntent(IntentKind.REST)
        if (
            observation.behavior is BehaviorState.EXPLORE
            and observation.target_valid
            and not observation.at_target
            and observation.target_cell is not None
            and observation.target_x_m is not None
            and observation.target_z_m is not None
        ):
            return CreatureIntent(
                IntentKind.EXPLORE,
                observation.target_cell,
                observation.target_x_m,
                observation.target_z_m,
            )
        return self._explore(observation, rng)

    @staticmethod
    def _explore(
        observation: CreatureObservation,
        rng: random.Random,
    ) -> CreatureIntent:
        if not observation.exploration_cells:
            return CreatureIntent(IntentKind.IDLE)
        cell_index, x_m, z_m = observation.exploration_cells[
            rng.randrange(len(observation.exploration_cells))
        ]
        return CreatureIntent(IntentKind.EXPLORE, cell_index, x_m, z_m)
