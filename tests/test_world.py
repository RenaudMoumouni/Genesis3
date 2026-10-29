from genesis.simulation.world import WorldState
from genesis.simulation.config import SimulationConfig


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
