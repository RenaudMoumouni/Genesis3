from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from enum import Enum
from fractions import Fraction
from typing import Any

import numpy as np

from genesis.simulation.config import SimulationConfig


class WeatherRegime(str, Enum):
    CLEAR = "clear"
    CLOUDY = "cloudy"
    RAIN = "rain"
    STORM = "storm"


@dataclass
class WeatherState:
    temperature_c: float
    relative_humidity: float
    cloud_cover: float
    precipitation_mm_h: float
    wind_speed_m_s: float
    wind_direction_rad: float
    storm_intensity: float
    regime: WeatherRegime
    episode_remaining_seconds: float
    episode_duration_seconds: float
    revision: int = 0
    lightning_event_id: int = 0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["regime"] = self.regime.value
        return data


_DURATION_RANGES = {
    WeatherRegime.CLEAR: (2 * 3600, 12 * 3600),
    WeatherRegime.CLOUDY: (1 * 3600, 8 * 3600),
    WeatherRegime.RAIN: (0.5 * 3600, 6 * 3600),
    WeatherRegime.STORM: (0.25 * 3600, 2 * 3600),
}

_TRANSITIONS = {
    WeatherRegime.CLEAR: (0.45, 0.45, 0.09, 0.01),
    WeatherRegime.CLOUDY: (0.25, 0.35, 0.33, 0.07),
    WeatherRegime.RAIN: (0.15, 0.40, 0.35, 0.10),
    WeatherRegime.STORM: (0.20, 0.45, 0.30, 0.05),
}

_REGIMES = tuple(WeatherRegime)


class WeatherSystem:
    def __init__(self, seed: int, config: SimulationConfig):
        self.config = config
        self.rng = np.random.default_rng(np.random.SeedSequence([seed, 0x57454154]))
        self._step_seconds = config.elapsed_seconds(config.weather_step_ticks)
        self._regime_step_seconds = config.elapsed_seconds(config.weather_regime_ticks)
        self._accumulator = Fraction(0)
        self._regime_accumulator = Fraction(0)
        self._processed_seconds = Fraction(0)
        self._targets: dict[str, float] = {}
        self.state = WeatherState(
            temperature_c=14.0,
            relative_humidity=0.5,
            cloud_cover=0.2,
            precipitation_mm_h=0.0,
            wind_speed_m_s=3.0,
            wind_direction_rad=0.0,
            storm_intensity=0.0,
            regime=WeatherRegime.CLEAR,
            episode_remaining_seconds=0.0,
            episode_duration_seconds=0.0,
        )
        self._begin_episode(WeatherRegime.CLEAR, initialize=True)

    def advance(self, elapsed_sim_seconds: Fraction, day_fraction: float) -> None:
        elapsed = _as_non_negative_fraction(elapsed_sim_seconds)
        if not math.isfinite(day_fraction) or not 0 <= day_fraction <= 1:
            raise ValueError("day_fraction must be finite and between 0 and 1")
        self._accumulator += elapsed
        while self._accumulator >= self._step_seconds:
            self._accumulator -= self._step_seconds
            self._processed_seconds += self._step_seconds
            self._regime_accumulator += self._step_seconds
            step_day_fraction = float((self._processed_seconds % 86_400) / 86_400)
            while self._regime_accumulator >= self._regime_step_seconds:
                self._regime_accumulator -= self._regime_step_seconds
                if self.state.episode_remaining_seconds <= 0:
                    probabilities = _TRANSITIONS[self.state.regime]
                    next_index = int(self.rng.choice(len(_REGIMES), p=probabilities))
                    self._begin_episode(_REGIMES[next_index])
            self._advance_step(float(self._step_seconds), step_day_fraction)

    def _advance_step(self, elapsed_seconds: float, day_fraction: float) -> None:
        diurnal_temperature = 14 + 6 * math.sin(math.tau * (day_fraction - 0.25))
        temperature_target = diurnal_temperature + self._targets["temperature_anomaly"]
        self.state.temperature_c = _ease(
            self.state.temperature_c, temperature_target, elapsed_seconds, 3 * 3600,
        )
        self.state.relative_humidity = _bounded(_ease(
            self.state.relative_humidity, self._targets["humidity"], elapsed_seconds, 3600,
        ))
        self.state.cloud_cover = _bounded(_ease(
            self.state.cloud_cover, self._targets["cloud"], elapsed_seconds, 45 * 60,
        ))
        self.state.precipitation_mm_h = max(0.0, min(60.0, _ease(
            self.state.precipitation_mm_h, self._targets["precipitation"], elapsed_seconds, 20 * 60,
        )))
        self.state.wind_speed_m_s = max(0.0, min(30.0, _ease(
            self.state.wind_speed_m_s, self._targets["wind_speed"], elapsed_seconds, 90 * 60,
        )))
        self.state.wind_direction_rad = _ease_angle(
            self.state.wind_direction_rad,
            self._targets["wind_direction"],
            elapsed_seconds,
            2 * 3600,
        )
        self.state.storm_intensity = _bounded(_ease(
            self.state.storm_intensity, self._targets["storm"], elapsed_seconds, 15 * 60,
        ))
        if self.state.regime is WeatherRegime.STORM:
            probability = min(1.0, self.state.storm_intensity * elapsed_seconds / 480)
            if self.rng.random() < probability:
                self.state.lightning_event_id += 1

        self.state.episode_remaining_seconds = max(
            0.0, self.state.episode_remaining_seconds - elapsed_seconds,
        )
        self.state.revision += 1

    def _begin_episode(self, regime: WeatherRegime, initialize: bool = False) -> None:
        minimum, maximum = _DURATION_RANGES[regime]
        raw_duration = float(self.rng.uniform(minimum, maximum))
        step = float(self._step_seconds)
        duration = max(minimum, min(maximum, round(raw_duration / step) * step))
        targets = _target_ranges(regime)
        self._targets = {
            name: float(self.rng.uniform(lower, upper)) if lower != upper else lower
            for name, (lower, upper) in targets.items()
        }
        self.state.regime = regime
        self.state.episode_duration_seconds = duration
        self.state.episode_remaining_seconds = duration
        if initialize:
            self.state.temperature_c = 14 + self._targets["temperature_anomaly"]
            self.state.relative_humidity = self._targets["humidity"]
            self.state.cloud_cover = self._targets["cloud"]
            self.state.precipitation_mm_h = self._targets["precipitation"]
            self.state.wind_speed_m_s = self._targets["wind_speed"]
            self.state.wind_direction_rad = self._targets["wind_direction"]
            self.state.storm_intensity = self._targets["storm"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema": 1,
            "state": self.state.to_dict(),
            "targets": dict(self._targets),
            "accumulator": _fraction_dict(self._accumulator),
            "regime_accumulator": _fraction_dict(self._regime_accumulator),
            "processed_seconds": _fraction_dict(self._processed_seconds),
            "rng_state": self.rng.bit_generator.state,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], config: SimulationConfig) -> "WeatherSystem":
        if data.get("schema") != 1:
            raise ValueError("Unsupported weather schema")
        state_data = dict(data["state"])
        state_data["regime"] = WeatherRegime(state_data["regime"])
        _validate_weather_state(state_data)
        system = cls.__new__(cls)
        system.config = config
        system.rng = np.random.default_rng()
        system.rng.bit_generator.state = data["rng_state"]
        system._step_seconds = config.elapsed_seconds(config.weather_step_ticks)
        system._regime_step_seconds = config.elapsed_seconds(config.weather_regime_ticks)
        system._accumulator = _fraction_from_dict(data["accumulator"])
        system._regime_accumulator = _fraction_from_dict(
            data.get("regime_accumulator", {"numerator": 0, "denominator": 1}),
        )
        system._processed_seconds = _fraction_from_dict(data["processed_seconds"])
        system._targets = {name: float(value) for name, value in data["targets"].items()}
        target_ranges = _target_ranges(state_data["regime"])
        if set(system._targets) != set(target_ranges) or any(
            not math.isfinite(system._targets[name])
            or not minimum <= system._targets[name] <= maximum
            for name, (minimum, maximum) in target_ranges.items()
        ):
            raise ValueError("Invalid weather targets")
        if not 0 <= system._accumulator < system._step_seconds:
            raise ValueError("Invalid weather accumulator")
        if not 0 <= system._regime_accumulator < system._regime_step_seconds:
            raise ValueError("Invalid weather regime accumulator")
        if system._processed_seconds < 0:
            raise ValueError("Invalid processed weather time")
        system.state = WeatherState(**state_data)
        return system


def _validate_weather_state(state: dict[str, Any]) -> None:
    bounds = {
        "temperature_c": (-50, 60), "relative_humidity": (0, 1),
        "cloud_cover": (0, 1), "precipitation_mm_h": (0, 60),
        "wind_speed_m_s": (0, 30), "wind_direction_rad": (0, math.tau),
        "storm_intensity": (0, 1),
    }
    for name, (minimum, maximum) in bounds.items():
        value = state[name]
        if not isinstance(value, (int, float)) or not math.isfinite(value) or not minimum <= value <= maximum:
            raise ValueError(f"Invalid weather field: {name}")
    remaining = state["episode_remaining_seconds"]
    duration = state["episode_duration_seconds"]
    if not all(isinstance(value, (int, float)) and math.isfinite(value) for value in (remaining, duration)):
        raise ValueError("Invalid weather episode duration")
    if duration <= 0 or remaining < 0 or remaining > duration:
        raise ValueError("Invalid weather episode duration")
    minimum, maximum = _DURATION_RANGES[state["regime"]]
    if not minimum <= duration <= maximum:
        raise ValueError("Invalid weather episode duration")
    for name in ("revision", "lightning_event_id"):
        if isinstance(state[name], bool) or not isinstance(state[name], int) or state[name] < 0:
            raise ValueError(f"Invalid weather field: {name}")


def _target_ranges(regime: WeatherRegime) -> dict[str, tuple[float, float]]:
    common = {"wind_direction": (0.0, math.tau)}
    if regime is WeatherRegime.CLEAR:
        return common | {
            "temperature_anomaly": (-1.0, 2.0), "humidity": (0.3, 0.6),
            "cloud": (0.05, 0.3), "precipitation": (0.0, 0.0),
            "wind_speed": (1.0, 5.0), "storm": (0.0, 0.0),
        }
    if regime is WeatherRegime.CLOUDY:
        return common | {
            "temperature_anomaly": (-2.0, 1.0), "humidity": (0.5, 0.8),
            "cloud": (0.5, 0.85), "precipitation": (0.0, 0.2),
            "wind_speed": (2.0, 7.0), "storm": (0.0, 0.0),
        }
    if regime is WeatherRegime.RAIN:
        return common | {
            "temperature_anomaly": (-4.0, 0.0), "humidity": (0.75, 0.98),
            "cloud": (0.8, 1.0), "precipitation": (1.0, 12.0),
            "wind_speed": (2.0, 10.0), "storm": (0.0, 0.2),
        }
    return common | {
        "temperature_anomaly": (-5.0, -1.0), "humidity": (0.85, 1.0),
        "cloud": (0.9, 1.0), "precipitation": (8.0, 35.0),
        "wind_speed": (8.0, 20.0), "storm": (0.6, 1.0),
    }


def _ease(current: float, target: float, elapsed_seconds: float, time_constant: float) -> float:
    return target + (current - target) * math.exp(-elapsed_seconds / time_constant)


def _ease_angle(current: float, target: float, elapsed_seconds: float, time_constant: float) -> float:
    difference = (target - current + math.pi) % math.tau - math.pi
    factor = 1 - math.exp(-elapsed_seconds / time_constant)
    return (current + difference * factor) % math.tau


def _bounded(value: float) -> float:
    return max(0.0, min(1.0, value))


def _as_non_negative_fraction(value: Fraction) -> Fraction:
    if isinstance(value, bool):
        raise ValueError("elapsed_sim_seconds must be non-negative")
    try:
        fraction = value if isinstance(value, Fraction) else Fraction(value)
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ValueError("elapsed_sim_seconds must be finite") from exc
    if fraction < 0:
        raise ValueError("elapsed_sim_seconds must be non-negative")
    return fraction


def _fraction_dict(value: Fraction) -> dict[str, int]:
    return {"numerator": value.numerator, "denominator": value.denominator}


def _fraction_from_dict(value: dict[str, int]) -> Fraction:
    return Fraction(value["numerator"], value["denominator"])
