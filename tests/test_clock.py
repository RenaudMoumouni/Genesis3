import pytest
from genesis.simulation.clock import SimulationClock
from genesis.simulation.config import SimulationConfig


def test_clock_determinism():
    c1 = SimulationClock(seed=42)
    c2 = SimulationClock(seed=42)
    for _ in range(100):
        c1.tick()
        c2.tick()
    assert c1.time == c2.time
    assert c1.tick_count == c2.tick_count


def test_clock_tick_increments():
    c = SimulationClock(seed=1, tick_rate=20.0)
    c.tick()
    assert c.tick_count == 1
    assert c.time == pytest.approx(3.6)


def test_clock_dt():
    c = SimulationClock(seed=1, tick_rate=10.0)
    assert c.dt == pytest.approx(7.2)


def test_clock_serialization_roundtrip():
    c1 = SimulationClock(seed=42)
    for _ in range(50):
        c1.tick()
    data = c1.to_dict()
    c2 = SimulationClock.from_dict(data)
    for _ in range(50):
        c1.tick()
        c2.tick()
    assert c1.time == c2.time
    assert c1.tick_count == c2.tick_count


def test_clock_rng_determinism_after_restore():
    c1 = SimulationClock(seed=42)
    for _ in range(50):
        c1.tick()
    data = c1.to_dict()
    c2 = SimulationClock.from_dict(data)
    r1 = c1.rng.random()
    r2 = c2.rng.random()
    assert r1 == r2


def test_clock_derives_exact_day_from_tick_count():
    clock = SimulationClock(seed=42, config=SimulationConfig())

    clock.tick(24_000)

    assert clock.tick_count == 24_000
    assert clock.time == 86_400
    assert clock.day_index == 1
    assert clock.day_fraction == 0


def test_clock_batch_tick_matches_individual_ticks():
    batched = SimulationClock(seed=42)
    individual = SimulationClock(seed=42)

    batched.tick(100)
    for _ in range(100):
        individual.tick()

    assert batched.to_dict() == individual.to_dict()


def test_clock_loads_legacy_state_without_config():
    source = SimulationClock(seed=42)
    source.tick(50)
    legacy = source.to_dict()
    legacy.pop("config", None)

    restored = SimulationClock.from_dict(legacy)

    assert restored.tick_count == 50
    assert restored.time == 180
    assert restored.config == SimulationConfig()


@pytest.mark.parametrize("steps", [-1, 1.5, True])
def test_clock_rejects_invalid_tick_steps(steps):
    with pytest.raises(ValueError):
        SimulationClock(seed=1).tick(steps)
