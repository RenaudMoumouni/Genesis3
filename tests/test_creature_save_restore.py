import copy
import math

import pytest

from genesis.simulation.engine import SimulationEngine
from genesis.simulation.world import WorldState


def test_world_ticks_ecosystem_before_creatures(monkeypatch):
    world = WorldState(seed=42)
    calls = []
    ecosystem_advance = world.ecosystem.advance
    creature_advance = world.creatures.advance

    def record_ecosystem(*args, **kwargs):
        calls.append(("ecosystem", world.tick_count))
        return ecosystem_advance(*args, **kwargs)

    def record_creatures(*args, **kwargs):
        calls.append(("creatures", world.tick_count))
        return creature_advance(*args, **kwargs)

    monkeypatch.setattr(world.ecosystem, "advance", record_ecosystem)
    monkeypatch.setattr(world.creatures, "advance", record_creatures)

    world.tick()

    assert calls == [("ecosystem", 1), ("creatures", 1)]


def test_phase1_save_without_creatures_spawns_deterministically_at_restored_tick():
    original = WorldState(seed=7)
    original.run_ticks(125)
    legacy = original.to_dict()
    legacy["modules"].pop("creatures")

    first = WorldState.from_dict(copy.deepcopy(legacy))
    second = WorldState.from_dict(copy.deepcopy(legacy))

    assert first.tick_count == 125
    assert first.creatures.to_dict() == second.creatures.to_dict()
    assert len(first.creatures.creatures) == 10


@pytest.mark.parametrize("split_tick", [1, 99, 100, 999, 1_000])
def test_creature_save_restore_is_exact_across_cadence_boundaries(split_tick):
    uninterrupted = WorldState(seed=11)
    split = WorldState(seed=11)

    uninterrupted.run_ticks(split_tick + 125)
    split.run_ticks(split_tick)
    restored = WorldState.from_dict(copy.deepcopy(split.to_dict()))
    restored.run_ticks(125)

    assert restored.to_dict() == uninterrupted.to_dict()


def corruptions():
    return [
        lambda state: state["modules"]["creatures"].update(schema=999),
        lambda state: state["modules"]["creatures"]["creatures"][0].update(x_m=math.nan),
        lambda state: state["modules"]["creatures"]["creatures"][0].update(x_m=101),
        lambda state: state["modules"]["creatures"]["creatures"][0].update(x_m=-50, z_m=-45),
        lambda state: state["modules"]["creatures"]["creatures"].append(
            copy.deepcopy(state["modules"]["creatures"]["creatures"][0]),
        ),
        lambda state: state["modules"]["creatures"]["creatures"][0].update(target_cell=1_600),
        lambda state: state["modules"]["creatures"]["creatures"][0].update(path=[1_600]),
        lambda state: state["modules"]["creatures"]["stats"].update(alive_count=999),
        lambda state: state["modules"]["creatures"].update(rng_state=[1, 2, 3]),
    ]


@pytest.mark.parametrize("mutate", corruptions())
def test_corrupt_creature_save_is_rejected_before_engine_mutation(mutate):
    engine = SimulationEngine(seed=42)
    engine.run_headless(5)
    before = engine.get_state()
    invalid = copy.deepcopy(before)
    mutate(invalid)

    with pytest.raises(ValueError):
        engine.load_state(invalid)

    assert engine.get_state() == before


def test_paused_engine_restores_in_progress_route_and_rng_exactly():
    source = SimulationEngine(seed=5)
    source.run_headless(35)
    source.enqueue("pause")
    saved = source.get_state()

    restored = SimulationEngine(seed=99)
    restored.load_state(copy.deepcopy(saved))

    assert restored.paused
    assert restored.get_state() == saved


def test_headless_uses_normal_world_tick_path():
    headless = SimulationEngine(seed=13)
    manual = SimulationEngine(seed=13)

    state = headless.run_headless(250)
    manual.world.run_ticks(250)

    assert state == manual.get_state()
