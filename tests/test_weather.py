from fractions import Fraction
import math

from genesis.modules.weather import WeatherRegime, WeatherSystem
from genesis.simulation.config import SimulationConfig


def _advance_days(system: WeatherSystem, days: int, chunk_seconds: int = 1800):
    regimes = []
    durations = []
    lightning_ids = []
    previous_remaining = system.state.episode_remaining_seconds
    previous_lightning = system.state.lightning_event_id
    for elapsed in range(chunk_seconds, days * 86_400 + 1, chunk_seconds):
        system.advance(Fraction(chunk_seconds), (elapsed % 86_400) / 86_400)
        if system.state.episode_remaining_seconds > previous_remaining:
            regimes.append(system.state.regime)
            durations.append(system.state.episode_duration_seconds)
        previous_remaining = system.state.episode_remaining_seconds
        if system.state.lightning_event_id != previous_lightning:
            lightning_ids.append(system.state.lightning_event_id)
            previous_lightning = system.state.lightning_event_id
    return regimes, durations, lightning_ids


def test_weather_is_deterministic_for_same_seed_and_elapsed_time():
    first = WeatherSystem(seed=42, config=SimulationConfig())
    second = WeatherSystem(seed=42, config=SimulationConfig())

    _advance_days(first, 10)
    _advance_days(second, 10)

    assert first.to_dict() == second.to_dict()


def test_weather_differs_for_different_seeds():
    first = WeatherSystem(seed=42, config=SimulationConfig())
    second = WeatherSystem(seed=43, config=SimulationConfig())

    _advance_days(first, 3)
    _advance_days(second, 3)

    assert first.to_dict() != second.to_dict()


def test_weather_remains_finite_and_bounded_for_ninety_days():
    system = WeatherSystem(seed=42, config=SimulationConfig())
    regimes, durations, _ = _advance_days(system, 90)

    state = system.state
    assert all(math.isfinite(value) for value in (
        state.temperature_c,
        state.relative_humidity,
        state.cloud_cover,
        state.precipitation_mm_h,
        state.wind_speed_m_s,
        state.wind_direction_rad,
        state.storm_intensity,
        state.episode_remaining_seconds,
    ))
    assert -50 <= state.temperature_c <= 60
    assert 0 <= state.relative_humidity <= 1
    assert 0 <= state.cloud_cover <= 1
    assert 0 <= state.precipitation_mm_h <= 60
    assert 0 <= state.wind_speed_m_s <= 30
    assert 0 <= state.wind_direction_rad < math.tau
    assert 0 <= state.storm_intensity <= 1
    assert set(regimes) >= {WeatherRegime.CLEAR, WeatherRegime.CLOUDY, WeatherRegime.RAIN}
    assert len(set(durations)) > 8

    cycle = [WeatherRegime.CLEAR, WeatherRegime.CLOUDY, WeatherRegime.RAIN, WeatherRegime.STORM]
    assert regimes[:12] != (cycle * 3)


def test_episode_durations_respect_regime_ranges():
    system = WeatherSystem(seed=7, config=SimulationConfig())
    regimes, durations, _ = _advance_days(system, 30)
    ranges = {
        WeatherRegime.CLEAR: (2 * 3600, 12 * 3600),
        WeatherRegime.CLOUDY: (1 * 3600, 8 * 3600),
        WeatherRegime.RAIN: (Fraction(1, 2) * 3600, 6 * 3600),
        WeatherRegime.STORM: (Fraction(1, 4) * 3600, 2 * 3600),
    }

    for regime, duration in zip(regimes, durations, strict=True):
        minimum, maximum = ranges[regime]
        assert minimum <= duration <= maximum


def test_weather_batching_consumes_identical_fixed_substeps():
    granular = WeatherSystem(seed=42, config=SimulationConfig())
    batched = WeatherSystem(seed=42, config=SimulationConfig())

    for _ in range(100):
        granular.advance(Fraction(72), 0.5)
    for _ in range(10):
        batched.advance(Fraction(720), 0.5)

    assert granular.to_dict() == batched.to_dict()


def test_weather_roundtrip_continues_exactly():
    original = WeatherSystem(seed=42, config=SimulationConfig())
    original.advance(Fraction(12_345), 0.3)
    restored = WeatherSystem.from_dict(original.to_dict(), SimulationConfig())

    original.advance(Fraction(54_321), 0.9)
    restored.advance(Fraction(54_321), 0.9)

    assert original.to_dict() == restored.to_dict()


def test_regime_decisions_use_configured_cadence():
    fast = WeatherSystem(seed=42, config=SimulationConfig(weather_regime_ticks=20))
    slow = WeatherSystem(seed=42, config=SimulationConfig(weather_regime_ticks=500))
    fast.state.episode_remaining_seconds = 0
    slow.state.episode_remaining_seconds = 0

    fast.advance(Fraction(72), 0.5)
    slow.advance(Fraction(72), 0.5)

    assert fast.state.episode_remaining_seconds > 0
    assert slow.state.episode_remaining_seconds == 0


def test_weather_restore_rejects_non_finite_and_invalid_duration():
    source = WeatherSystem(seed=42, config=SimulationConfig()).to_dict()
    source["state"]["temperature_c"] = float("nan")
    try:
        WeatherSystem.from_dict(source, SimulationConfig())
    except ValueError:
        pass
    else:
        raise AssertionError("non-finite weather save was accepted")

    source = WeatherSystem(seed=42, config=SimulationConfig()).to_dict()
    source["state"]["episode_remaining_seconds"] = -1
    try:
        WeatherSystem.from_dict(source, SimulationConfig())
    except ValueError:
        pass
    else:
        raise AssertionError("negative episode duration was accepted")

    source = WeatherSystem(seed=42, config=SimulationConfig()).to_dict()
    source["targets"]["temperature_anomaly"] = 1e308
    source["state"]["episode_duration_seconds"] = 1e308
    source["state"]["episode_remaining_seconds"] = 1e308
    try:
        WeatherSystem.from_dict(source, SimulationConfig())
    except ValueError:
        pass
    else:
        raise AssertionError("out-of-range finite weather save was accepted")


def test_lightning_ids_are_monotonic_and_only_change_during_storms():
    system = WeatherSystem(seed=42, config=SimulationConfig())
    previous = 0
    observed = []
    for elapsed in range(0, 90 * 86_400, 72):
        system.advance(Fraction(72), (elapsed % 86_400) / 86_400)
        current = system.state.lightning_event_id
        if current != previous:
            assert current == previous + 1
            assert system.state.regime is WeatherRegime.STORM
            observed.append(current)
            previous = current
    assert observed
