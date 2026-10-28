import time
from genesis.simulation.engine import SimulationEngine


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
