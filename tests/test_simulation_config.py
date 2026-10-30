from fractions import Fraction
from pathlib import Path

import pytest

from genesis.simulation.config import SimulationConfig


def test_default_config_matches_twenty_minute_day():
    config = SimulationConfig()

    assert config.tick_rate == 20
    assert config.ticks_per_day == 24_000
    assert config.simulated_seconds_per_tick == Fraction(18, 5)
    assert config.elapsed_seconds(24_000) == Fraction(86_400)


def test_default_world_data_path_is_canonical_shared_json():
    path = SimulationConfig().resolved_world_data_path

    assert path.name == "water-bodies.json"
    assert path.parent.name == "world"
    assert path.is_file()


def test_explicit_world_data_path_is_preserved(tmp_path: Path):
    path = tmp_path / "water.json"

    assert SimulationConfig(world_data_path=path).resolved_world_data_path == path.resolve()


@pytest.mark.parametrize(
    "overrides",
    [
        {"tick_rate": 0},
        {"tick_rate": 20.5},
        {"real_seconds_per_day": 0},
        {"weather_step_ticks": -1},
        {"weather_regime_ticks": 1.5},
        {"soil_step_ticks": False},
        {"vegetation_step_ticks": 0},
        {"creature_population": 0},
        {"creature_decision_ticks": 1.5},
    ],
)
def test_config_rejects_non_positive_or_non_integral_values(overrides):
    with pytest.raises(ValueError):
        SimulationConfig(**overrides)
