from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
import math

from genesis.modules.creatures.state import BehaviorState, CreatureState, DeathCause


@dataclass(frozen=True)
class PhysiologyRates:
    basal_energy_per_hour: float
    moving_energy_per_hour: float
    basal_hydration_per_hour: float
    moving_hydration_per_hour: float
    moving_stamina_per_hour: float
    resting_stamina_per_hour: float
    eating_kg_per_hour: float
    energy_per_kg_food: float
    drinking_hydration_per_hour: float
    starving_health_per_hour: float
    dehydrated_health_per_hour: float
    resting_health_per_hour: float


ROE_DEER_RATES = PhysiologyRates(
    basal_energy_per_hour=0.010,
    moving_energy_per_hour=0.006,
    basal_hydration_per_hour=0.015,
    moving_hydration_per_hour=0.008,
    moving_stamina_per_hour=0.18,
    resting_stamina_per_hour=0.35,
    eating_kg_per_hour=0.40,
    energy_per_kg_food=0.12,
    drinking_hydration_per_hour=0.60,
    starving_health_per_hour=0.025,
    dehydrated_health_per_hour=0.050,
    resting_health_per_hour=0.010,
)


_MOVING_BEHAVIORS = {
    BehaviorState.EXPLORE,
    BehaviorState.SEEK_FOOD,
    BehaviorState.SEEK_WATER,
}


def advance_physiology(
    creature: CreatureState,
    elapsed_sim_seconds: Fraction,
    food_kg: float = 0,
    drinking: bool = False,
) -> None:
    hours = _elapsed_hours(elapsed_sim_seconds)
    if not math.isfinite(food_kg) or food_kg < 0:
        raise ValueError("food_kg must be finite and non-negative")
    if not isinstance(drinking, bool):
        raise ValueError("drinking must be a boolean")
    if not creature.alive:
        return

    rates = ROE_DEER_RATES
    moving = creature.behavior in _MOVING_BEHAVIORS
    energy_start = min(1.0, creature.energy + food_kg * rates.energy_per_kg_food)
    hydration_start = creature.hydration
    if drinking:
        hydration_start = min(
            1.0,
            hydration_start + rates.drinking_hydration_per_hour * hours,
        )

    energy_cost = rates.basal_energy_per_hour
    hydration_cost = rates.basal_hydration_per_hour
    if moving:
        energy_cost += rates.moving_energy_per_hour
        hydration_cost += rates.moving_hydration_per_hour

    creature.energy = _clamp(energy_start - energy_cost * hours)
    creature.hydration = _clamp(hydration_start - hydration_cost * hours)
    if moving:
        creature.stamina = _clamp(
            creature.stamina - rates.moving_stamina_per_hour * hours,
        )
    elif creature.behavior is BehaviorState.REST:
        creature.stamina = _clamp(
            creature.stamina + rates.resting_stamina_per_hour * hours,
        )

    starving_hours = _critical_hours(energy_start, energy_cost, hours)
    dehydrated_hours = _critical_hours(hydration_start, hydration_cost, hours)
    health_delta = -(
        starving_hours * rates.starving_health_per_hour
        + dehydrated_hours * rates.dehydrated_health_per_hour
    )
    if (
        creature.behavior is BehaviorState.REST
        and creature.energy > 0.5
        and creature.hydration > 0.5
    ):
        health_delta += rates.resting_health_per_hour * hours
    creature.health = _clamp(creature.health + health_delta)

    if creature.health == 0:
        creature.alive = False
        creature.behavior = BehaviorState.DEAD
        creature.speed_m_s = 0
        creature.death_cause = (
            DeathCause.DEHYDRATION
            if dehydrated_hours > 0
            else DeathCause.STARVATION
        )


@lru_cache(maxsize=16)
def _elapsed_hours(value: Fraction) -> float:
    if isinstance(value, bool):
        raise ValueError("elapsed_sim_seconds must be finite and non-negative")
    try:
        seconds = value if isinstance(value, Fraction) else Fraction(value)
    except (TypeError, ValueError, ZeroDivisionError, OverflowError) as exc:
        raise ValueError("elapsed_sim_seconds must be finite and non-negative") from exc
    if seconds < 0:
        raise ValueError("elapsed_sim_seconds must be finite and non-negative")
    hours = float(seconds / 3_600)
    if not math.isfinite(hours):
        raise ValueError("elapsed_sim_seconds must be finite and non-negative")
    return hours


def _critical_hours(start: float, loss_per_hour: float, hours: float) -> float:
    if loss_per_hour <= 0:
        return 0
    return max(0.0, hours - start / loss_per_hour)


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))
