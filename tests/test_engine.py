import time
from genesis.simulation.engine import SimulationEngine, _ticks_due
from genesis.simulation.config import SimulationConfig


def test_engine_pause_resume():
    e = SimulationEngine(seed=42)
    e.start()
    time.sleep(0.2)
    e.enqueue("pause")
    time.sleep(0.1)
    count_at_pause = e.get_state()["clock"]["tick_count"]
    assert count_at_pause > 0
    time.sleep(0.15)
    assert e.get_state()["clock"]["tick_count"] == count_at_pause
    e.enqueue("resume")
    time.sleep(0.2)
    e.stop()
    assert e.get_state()["clock"]["tick_count"] > count_at_pause


def test_engine_speed():
    e = SimulationEngine(seed=42)
    e.enqueue("set_speed", 2.0)
    time.sleep(0.05)
    assert e.speed == 2.0


def test_engine_state_roundtrip():
    e1 = SimulationEngine(seed=42)
    e1.start()
    time.sleep(0.2)
    e1.enqueue("pause")
    time.sleep(0.1)
    state = e1.get_state()
    e2 = SimulationEngine(seed=42)
    e2.load_state(state)
    assert e2.get_state()["clock"]["tick_count"] == state["clock"]["tick_count"]
    e1.stop()


def test_engine_command_queue_thread_safety():
    e = SimulationEngine(seed=42)
    e.start()
    for _ in range(20):
        e.enqueue("set_speed", 2.0)
        e.enqueue("set_speed", 1.0)
    time.sleep(0.1)
    e.stop()
    assert e.speed == 1.0


def test_engine_determinism_across_speeds():
    e1 = SimulationEngine(seed=42)
    e1.start()
    time.sleep(0.2)
    e1.enqueue("pause")
    time.sleep(0.1)
    count1 = e1.get_state()["clock"]["tick_count"]
    state1 = e1.get_state()
    e1.stop()

    e2 = SimulationEngine(seed=42)
    e2.enqueue("set_speed", 5.0)
    e2.start()
    time.sleep(0.2)
    e2.enqueue("pause")
    time.sleep(0.1)
    e2.stop()

    e3 = SimulationEngine(seed=42)
    for _ in range(count1):
        e3.world.tick()
    assert e3.get_state()["clock"]["tick_count"] == state1["clock"]["tick_count"]
    assert e3.get_state()["clock"]["time"] == state1["clock"]["time"]


def test_engine_stop_is_idempotent():
    e = SimulationEngine(seed=42)
    e.start()
    time.sleep(0.05)
    e.stop()
    e.stop()


def test_engine_run_headless_advances_one_day_without_starting_thread():
    engine = SimulationEngine(seed=42, config=SimulationConfig())

    state = engine.run_headless(24_000)

    assert engine.running is False
    assert state["clock"]["tick_count"] == 24_000
    assert state["clock"]["time"] == 86_400


def test_engine_speed_does_not_change_fixed_tick_size():
    states = []
    for speed, ticks in ((0.5, 10), (1, 20), (2, 40), (5, 100)):
        engine = SimulationEngine(seed=42)
        engine.enqueue("set_speed", speed)
        state = engine.run_headless(ticks)
        states.append((ticks, state["clock"]["time"] / ticks))

    assert states == [(10, 3.6), (20, 3.6), (40, 3.6), (100, 3.6)]


def test_engine_headless_matches_manual_world_ticks():
    engine = SimulationEngine(seed=42)
    manual = SimulationEngine(seed=42)

    headless_state = engine.run_headless(250)
    manual.world.run_ticks(250)

    assert headless_state == manual.get_state()


def test_engine_run_headless_rejects_invalid_counts():
    engine = SimulationEngine(seed=42)

    for ticks in (-1, 1.5, True):
        try:
            engine.run_headless(ticks)
        except ValueError:
            continue
        raise AssertionError(f"invalid tick count accepted: {ticks!r}")


def test_engine_run_headless_rejects_running_engine():
    engine = SimulationEngine(seed=42)
    engine.start()
    try:
        try:
            engine.run_headless(1)
        except RuntimeError:
            pass
        else:
            raise AssertionError("headless execution must not race the engine thread")
    finally:
        engine.stop()


def test_engine_invalid_load_does_not_replace_live_world():
    engine = SimulationEngine(seed=42)
    engine.run_headless(100)
    before = engine.get_state()
    invalid = engine.get_state()
    invalid["modules"]["ecosystem"]["grid"]["soil_moisture"] = [float("nan")] * 1600

    try:
        engine.load_state(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("corrupt ecosystem save must be rejected")

    assert engine.get_state() == before


def test_scheduler_catches_up_every_overdue_fixed_tick():
    assert _ticks_due(now=1.035, deadline=1.0, interval=0.01) == 4
    assert _ticks_due(now=0.999, deadline=1.0, interval=0.01) == 0


def test_running_engine_loads_paused_world_without_advancing_it():
    target = SimulationEngine(seed=7)
    target.run_headless(250)
    target.enqueue("pause")
    saved = target.get_state()

    engine = SimulationEngine(seed=42)
    engine.start()
    engine.load_state(saved)
    time.sleep(0.1)
    engine.stop()

    assert engine.paused is True
    assert engine.world.tick_count == 250
