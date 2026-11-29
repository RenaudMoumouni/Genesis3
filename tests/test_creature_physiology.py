from fractions import Fraction
import math

import pytest

from genesis.modules.creatures.physiology import (
    ROE_DEER_RATES,
    _elapsed_hours,
    advance_physiology,
)
from genesis.modules.creatures.state import BehaviorState, CreatureState, DeathCause


def creature(**changes) -> CreatureState:
    values = {
        "id": "herbivore-0001",
        "species_id": "roe-deer",
        "behavior": BehaviorState.IDLE,
        "energy": 0.9,
        "hydration": 0.9,
        "stamina": 0.9,
        "health": 1.0,
    }
    values.update(changes)
    return CreatureState(**values)


def reserves(value: CreatureState) -> tuple[float, float, float, float]:
    return value.energy, value.hydration, value.stamina, value.health


def test_physiology_uses_elapsed_simulated_time():
    assert ROE_DEER_RATES.basal_energy_per_hour == 0.010
    assert ROE_DEER_RATES.moving_energy_per_hour == 0.006
    assert ROE_DEER_RATES.basal_hydration_per_hour == 0.015
    assert ROE_DEER_RATES.moving_hydration_per_hour == 0.008
    assert ROE_DEER_RATES.moving_stamina_per_hour == 0.18
    assert ROE_DEER_RATES.resting_stamina_per_hour == 0.35
    assert ROE_DEER_RATES.eating_kg_per_hour == 0.40
    assert ROE_DEER_RATES.energy_per_kg_food == 0.12
    assert ROE_DEER_RATES.drinking_hydration_per_hour == 0.60
    assert ROE_DEER_RATES.starving_health_per_hour == 0.025
    assert ROE_DEER_RATES.dehydrated_health_per_hour == 0.050
    assert ROE_DEER_RATES.resting_health_per_hour == 0.010

    single = creature(behavior=BehaviorState.EXPLORE)
    divided = creature(behavior=BehaviorState.EXPLORE)

    advance_physiology(single, Fraction(3_600))
    for _ in range(10):
        advance_physiology(divided, Fraction(360))

    assert reserves(single) == pytest.approx(reserves(divided), abs=1e-12)
    assert single.hunger == pytest.approx(1 - single.energy)
    assert single.thirst == pytest.approx(1 - single.hydration)


def test_fixed_elapsed_conversion_is_cached():
    _elapsed_hours.cache_clear()

    assert _elapsed_hours(Fraction(18, 5)) == 0.001
    assert _elapsed_hours(Fraction(18, 5)) == 0.001

    assert _elapsed_hours.cache_info().hits == 1
    assert _elapsed_hours.cache_info().misses == 1


def test_eating_drinking_and_rest_restore_distinct_reserves():
    eating = creature(behavior=BehaviorState.EAT, energy=0.4, hydration=0.6, stamina=0.2)
    drinking = creature(behavior=BehaviorState.DRINK, energy=0.4, hydration=0.4, stamina=0.2)
    resting = creature(
        behavior=BehaviorState.REST,
        energy=0.8,
        hydration=0.8,
        stamina=0.2,
        health=0.8,
    )

    advance_physiology(eating, Fraction(3_600), food_kg=0.4)
    advance_physiology(drinking, Fraction(3_600), drinking=True)
    advance_physiology(resting, Fraction(3_600))

    assert eating.energy == pytest.approx(0.438)
    assert eating.hydration == pytest.approx(0.585)
    assert eating.stamina == pytest.approx(0.2)
    assert drinking.energy == pytest.approx(0.39)
    assert drinking.hydration == pytest.approx(0.985)
    assert drinking.stamina == pytest.approx(0.2)
    assert resting.energy == pytest.approx(0.79)
    assert resting.hydration == pytest.approx(0.785)
    assert resting.stamina == pytest.approx(0.55)
    assert resting.health == pytest.approx(0.81)


def test_prolonged_deprivation_causes_death():
    animal = creature(energy=0.0, hydration=0.0)

    advance_physiology(animal, Fraction(3_600))
    assert animal.alive
    assert animal.health == pytest.approx(0.925)

    for _ in range(20):
        advance_physiology(animal, Fraction(3_600))

    assert not animal.alive
    assert animal.health == 0
    assert animal.behavior is BehaviorState.DEAD
    assert animal.death_cause is DeathCause.DEHYDRATION

    terminal = reserves(animal)
    advance_physiology(animal, Fraction(86_400), food_kg=100, drinking=True)
    assert reserves(animal) == terminal


@pytest.mark.parametrize("elapsed", [Fraction(-1), -0.1, math.nan, math.inf])
def test_physiology_rejects_non_finite_or_negative_elapsed_time(elapsed):
    animal = creature()
    before = reserves(animal)

    with pytest.raises(ValueError):
        advance_physiology(animal, elapsed)

    assert reserves(animal) == before
