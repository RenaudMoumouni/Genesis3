from genesis.simulation.world import WorldState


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
