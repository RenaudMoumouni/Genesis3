from genesis.simulation.world import WorldState
from genesis.simulation.config import SimulationConfig
import copy
import math

import pytest


def test_world_initial_state():
    w = WorldState(seed=42)
    assert w.tick_count == 0
    assert w.time == 0.0


def test_world_serialization_roundtrip():
    w = WorldState(seed=42)
    data = w.to_dict()
    w2 = WorldState.from_dict(data)
    assert w2.to_dict() == data


def test_world_tick_advances():
    w = WorldState(seed=42)
    w.tick()
    assert w.tick_count == 1
    assert w.time > 0.0


def test_world_determinism():
    w1 = WorldState(seed=42)
    w2 = WorldState(seed=42)
    for _ in range(100):
        w1.tick()
        w2.tick()
    assert w1.to_dict() == w2.to_dict()


def test_world_run_ticks_matches_repeated_ticks():
    batched = WorldState(seed=42)
    repeated = WorldState(seed=42)

    batched.run_ticks(100)
    for _ in range(100):
        repeated.tick()

    assert batched.to_dict() == repeated.to_dict()


def test_world_run_ticks_advances_one_configured_day():
    world = WorldState(seed=42, config=SimulationConfig())

    world.run_ticks(24_000)

    assert world.tick_count == 24_000
    assert world.time == 86_400


def test_world_run_ticks_zero_is_noop():
    world = WorldState(seed=42)
    before = world.to_dict()

    world.run_ticks(0)

    assert world.to_dict() == before


def test_world_run_ticks_rejects_negative_count():
    world = WorldState(seed=42)

    try:
        world.run_ticks(-1)
    except ValueError:
        pass
    else:
        raise AssertionError("negative tick count must be rejected")


@pytest.mark.parametrize(
    ("ticks", "weather_revision", "soil_revision", "vegetation_revision"),
    [
        (19, 0, 0, 0),
        (20, 1, 0, 0),
        (99, 4, 0, 0),
        (100, 5, 1, 0),
        (999, 49, 9, 0),
        (1000, 50, 10, 1),
    ],
)
def test_ecosystem_updates_only_on_fixed_tick_boundaries(
    ticks, weather_revision, soil_revision, vegetation_revision,
):
    world = WorldState(seed=42)

    world.run_ticks(ticks)

    assert world.ecosystem.weather.state.revision == weather_revision
    assert world.ecosystem.grid.soil_revision == soil_revision
    assert world.ecosystem.grid.vegetation_revision == vegetation_revision


def test_shared_boundary_uses_latest_weather_before_soil_and_vegetation():
    world = WorldState(seed=42)

    world.run_ticks(1000)

    revision = world.ecosystem.weather.state.revision
    assert world.ecosystem.last_soil_weather_revision == revision
    assert world.ecosystem.last_vegetation_weather_revision == revision


@pytest.mark.parametrize("ticks", [19, 20, 99, 100, 999, 1000, 23_999, 24_000])
def test_ecosystem_save_restore_is_exact_at_cadence_boundaries(ticks):
    original = WorldState(seed=42)
    original.run_ticks(ticks)
    restored = WorldState.from_dict(original.to_dict())

    assert restored.to_dict() == original.to_dict()

    original.run_ticks(1001)
    restored.run_ticks(1001)
    assert restored.to_dict() == original.to_dict()


@pytest.mark.parametrize(
    "mutate",
    [
        lambda state: state["modules"]["ecosystem"].update(schema=999),
        lambda state: state["modules"]["ecosystem"].update(water_dataset_version=999),
        lambda state: state["modules"]["ecosystem"]["grid"].update(dynamic_revision=-1),
        lambda state: state["modules"]["ecosystem"]["grid"]["soil_moisture"].pop(),
        lambda state: state["modules"]["ecosystem"]["grid"]["soil_moisture"].__setitem__(0, math.nan),
    ],
)
def test_world_rejects_corrupt_ecosystem_state(mutate):
    state = WorldState(seed=42).to_dict()
    mutate(state)

    with pytest.raises(ValueError):
        WorldState.from_dict(state)


def test_legacy_world_without_ecosystem_module_loads_deterministically():
    state = WorldState(seed=42).to_dict()
    state["modules"] = {}

    first = WorldState.from_dict(copy.deepcopy(state))
    second = WorldState.from_dict(copy.deepcopy(state))

    assert first.ecosystem.to_dict() == second.ecosystem.to_dict()
