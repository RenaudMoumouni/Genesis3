"""Run deterministic, externally observed Genesis 3 behavior studies."""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sys
import time
from typing import Iterable

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genesis.simulation.config import SimulationConfig
from genesis.simulation.world import WorldState
from tools.behavior_observer import BehaviorObserver, StudyResult


@dataclass(frozen=True)
class ResourceReduction:
    retained_fraction: float
    baseline_resource_kg: float
    initial_resource_kg: float


@dataclass(frozen=True)
class StudyCheckpoint:
    day: int
    result: StudyResult


@dataclass(frozen=True)
class ScenarioRun:
    scenario: str
    seed: int
    days: int
    retained_fraction: float
    baseline_resource_kg: float
    initial_resource_kg: float
    wall_seconds: float
    cpu_seconds: float
    observer_wall_seconds: float
    observer_cpu_seconds: float
    final_state_hash: str
    creature_rng_hash: str
    checkpoints: tuple[StudyCheckpoint, ...]
    daily: tuple[StudyCheckpoint, ...]


@dataclass(frozen=True)
class ObserverValidation:
    seed: int
    days: int
    equivalent: bool
    direct_state_hash: str
    observed_state_hash: str
    direct_rng_hash: str
    observed_rng_hash: str
    direct_wall_seconds: float
    observed_wall_seconds: float
    direct_cpu_seconds: float
    observed_cpu_seconds: float
    observer_wall_seconds: float
    observer_cpu_seconds: float


MEASUREMENTS = (
    ("alive/dead, deaths, food, distance, drinks, behavior totals", "exact"),
    ("biomass and accessible resource at observation time", "exact"),
    ("physiology minima/means and critical exposure", "sampled"),
    ("travel purpose and spatial cell occupancy", "sampled"),
    ("water-body use from drinking position nearest a bank point", "estimated"),
)


def reduce_accessible_resources(
    world: WorldState,
    retained_fraction: float,
) -> ResourceReduction:
    if (
        isinstance(retained_fraction, bool)
        or not isinstance(retained_fraction, (int, float))
        or not 0 < retained_fraction <= 1
    ):
        raise ValueError("retained_fraction must be in (0, 1]")
    retained = float(retained_fraction)
    grid = world.ecosystem.grid
    baseline = float(np.sum(grid.resource_kg))
    requested = {
        int(index): float(value) * (1 - retained)
        for index, value in enumerate(grid.resource_kg.flat)
        if value > 0
    }
    grid.consume_resources(requested)
    world.ecosystem.refresh_statistics(world.tick_count)
    return ResourceReduction(
        retained_fraction=retained,
        baseline_resource_kg=baseline,
        initial_resource_kg=float(np.sum(grid.resource_kg)),
    )


def run_scenario(
    scenario: str,
    seed: int,
    days: int,
    checkpoints: tuple[int, ...],
    output_root: Path,
    config: SimulationConfig | None = None,
    retained_fraction: float = 1.0,
) -> ScenarioRun:
    if not scenario or not isinstance(days, int) or isinstance(days, bool) or days <= 0:
        raise ValueError("scenario must be non-empty and days must be positive")
    if not checkpoints or checkpoints != tuple(sorted(set(checkpoints))):
        raise ValueError("checkpoints must be unique and ascending")
    if checkpoints[0] <= 0 or checkpoints[-1] > days:
        raise ValueError("checkpoints must fall within the scenario duration")

    world = WorldState(seed=seed, config=config)
    reduction = reduce_accessible_resources(world, retained_fraction)
    observer = BehaviorObserver(sample_ticks=100)
    if world.config.ticks_per_day % observer.sample_ticks:
        raise ValueError("ticks_per_day must be divisible by sample_ticks")

    daily: list[StudyCheckpoint] = []
    selected: list[StudyCheckpoint] = []
    observer_wall_seconds = 0.0
    observer_cpu_seconds = 0.0
    started_wall = time.perf_counter()
    started_cpu = time.process_time()
    for day in range(1, days + 1):
        for _ in range(world.config.ticks_per_day // observer.sample_ticks):
            world.run_ticks(observer.sample_ticks)
            observer_started_wall = time.perf_counter()
            observer_started_cpu = time.process_time()
            observer.observe(world)
            observer_wall_seconds += time.perf_counter() - observer_started_wall
            observer_cpu_seconds += time.process_time() - observer_started_cpu
        observer_started_wall = time.perf_counter()
        observer_started_cpu = time.process_time()
        result = observer.finish(world)
        observer_wall_seconds += time.perf_counter() - observer_started_wall
        observer_cpu_seconds += time.process_time() - observer_started_cpu
        checkpoint = StudyCheckpoint(day, result)
        daily.append(checkpoint)
        if day in checkpoints:
            selected.append(checkpoint)
    wall_seconds = time.perf_counter() - started_wall
    cpu_seconds = time.process_time() - started_cpu
    state_hash = _canonical_hash(world)
    rng_hash = _value_hash(world.creatures.rng.getstate())
    run = ScenarioRun(
        scenario=scenario,
        seed=seed,
        days=days,
        retained_fraction=reduction.retained_fraction,
        baseline_resource_kg=reduction.baseline_resource_kg,
        initial_resource_kg=reduction.initial_resource_kg,
        wall_seconds=wall_seconds,
        cpu_seconds=cpu_seconds,
        observer_wall_seconds=observer_wall_seconds,
        observer_cpu_seconds=observer_cpu_seconds,
        final_state_hash=state_hash,
        creature_rng_hash=rng_hash,
        checkpoints=tuple(selected),
        daily=tuple(daily),
    )
    write_exports(run, Path(output_root))
    return run


def validate_observer_equivalence(
    seed: int,
    days: int,
    output_root: Path,
    config: SimulationConfig | None = None,
) -> ObserverValidation:
    direct = WorldState(seed=seed, config=config)
    started_wall = time.perf_counter()
    started_cpu = time.process_time()
    direct.run_ticks(days * direct.config.ticks_per_day)
    direct_wall = time.perf_counter() - started_wall
    direct_cpu = time.process_time() - started_cpu
    direct_state_hash = _canonical_hash(direct)
    direct_rng_hash = _value_hash(direct.creatures.rng.getstate())

    observed = run_scenario(
        "validation-observed",
        seed,
        days,
        tuple(day for day in (1, 7, 30) if day <= days),
        Path(output_root),
        config=config,
    )
    validation = ObserverValidation(
        seed=seed,
        days=days,
        equivalent=(
            direct_state_hash == observed.final_state_hash
            and direct_rng_hash == observed.creature_rng_hash
        ),
        direct_state_hash=direct_state_hash,
        observed_state_hash=observed.final_state_hash,
        direct_rng_hash=direct_rng_hash,
        observed_rng_hash=observed.creature_rng_hash,
        direct_wall_seconds=direct_wall,
        observed_wall_seconds=observed.wall_seconds,
        direct_cpu_seconds=direct_cpu,
        observed_cpu_seconds=observed.cpu_seconds,
        observer_wall_seconds=observed.observer_wall_seconds,
        observer_cpu_seconds=observed.observer_cpu_seconds,
    )
    _write_json(Path(output_root) / "validation.json", {
        "seed": validation.seed,
        "days": validation.days,
        "equivalent": validation.equivalent,
        "direct_state_hash": validation.direct_state_hash,
        "observed_state_hash": validation.observed_state_hash,
        "direct_rng_hash": validation.direct_rng_hash,
        "observed_rng_hash": validation.observed_rng_hash,
        "direct_wall_seconds": validation.direct_wall_seconds,
        "observed_wall_seconds": validation.observed_wall_seconds,
        "direct_cpu_seconds": validation.direct_cpu_seconds,
        "observed_cpu_seconds": validation.observed_cpu_seconds,
        "observer_wall_seconds": validation.observer_wall_seconds,
        "observer_cpu_seconds": validation.observer_cpu_seconds,
    })
    return validation


def write_exports(run: ScenarioRun, output_root: Path) -> Path:
    destination = output_root / f"{run.scenario}-seed-{run.seed}"
    destination.mkdir(parents=True, exist_ok=True)
    metadata = {
        "schema": 1,
        "scenario": run.scenario,
        "seed": run.seed,
        "days": run.days,
        "retained_fraction": run.retained_fraction,
        "baseline_resource_kg": run.baseline_resource_kg,
        "initial_resource_kg": run.initial_resource_kg,
        "sample_ticks": run.daily[-1].result.sample_ticks,
        "checkpoints": [item.day for item in run.checkpoints],
        "final_state_hash": run.final_state_hash,
        "creature_rng_hash": run.creature_rng_hash,
    }
    _write_json(destination / "metadata.json", metadata)
    _write_json(destination / "timing.json", {
        "wall_seconds": run.wall_seconds,
        "cpu_seconds": run.cpu_seconds,
        "observer_wall_seconds": run.observer_wall_seconds,
        "observer_cpu_seconds": run.observer_cpu_seconds,
    })
    _write_csv(destination / "checkpoints.csv", _checkpoint_rows(run, run.checkpoints))
    _write_csv(destination / "daily.csv", _checkpoint_rows(run, run.daily))
    _write_csv(destination / "individuals.csv", _individual_rows(run))
    _write_csv(destination / "spatial.csv", _spatial_rows(run))
    _write_csv(destination / "water_bodies.csv", _water_rows(run))
    _write_csv(
        destination / "measurements.csv",
        ({"metric": metric, "measurement_type": kind} for metric, kind in MEASUREMENTS),
    )
    return destination


def _checkpoint_rows(
    run: ScenarioRun,
    checkpoints: Iterable[StudyCheckpoint],
) -> list[dict[str, object]]:
    rows = []
    for checkpoint in checkpoints:
        result = checkpoint.result
        individuals = result.individuals
        behavior = _sum_behavior(individuals)
        rows.append({
            "scenario": run.scenario,
            "seed": run.seed,
            "day": checkpoint.day,
            "tick": result.tick_count,
            "alive": result.alive_count,
            "dead": result.dead_count,
            "food_kg_exact": sum(item.consumed_food_kg for item in individuals),
            "distance_m_exact": sum(item.distance_traveled_m for item in individuals),
            "drinks_exact": sum(item.successful_drinks for item in individuals),
            "failed_plans_exact": result.failed_plans,
            "stuck_exact": result.stuck_detections,
            "biomass_kg_exact": result.total_biomass_kg,
            "resource_kg_exact": result.accessible_resource_kg,
            "energy_critical_s_sampled": sum(
                item.critical_energy_sampled_seconds for item in individuals
            ),
            "hydration_critical_s_sampled": sum(
                item.critical_hydration_sampled_seconds for item in individuals
            ),
            "travel_food_s_sampled": sum(
                item.travel_food_sampled_seconds for item in individuals
            ),
            "travel_water_s_sampled": sum(
                item.travel_water_sampled_seconds for item in individuals
            ),
            **{f"behavior_{name}_s_exact": behavior.get(name, 0.0) for name in (
                "exploration", "travel", "eating", "drinking", "resting", "idle"
            )},
        })
    return rows


def _individual_rows(run: ScenarioRun) -> list[dict[str, object]]:
    rows = []
    for checkpoint in run.checkpoints:
        for item in checkpoint.result.individuals:
            behavior = dict(item.behavior_seconds)
            rows.append({
                "scenario": run.scenario,
                "seed": run.seed,
                "day": checkpoint.day,
                "creature_id": item.creature_id,
                "alive_exact": item.alive,
                "death_tick_exact": item.death_tick,
                "death_cause_exact": item.death_cause,
                "food_kg_exact": item.consumed_food_kg,
                "distance_m_exact": item.distance_traveled_m,
                "drinks_exact": item.successful_drinks,
                "energy_min_sampled": item.energy_min,
                "energy_mean_sampled": item.energy_mean,
                "hydration_min_sampled": item.hydration_min,
                "hydration_mean_sampled": item.hydration_mean,
                "stamina_min_sampled": item.stamina_min,
                "health_min_sampled": item.health_min,
                "energy_episodes_sampled": item.critical_energy_episodes,
                "hydration_episodes_sampled": item.critical_hydration_episodes,
                "energy_critical_s_sampled": item.critical_energy_sampled_seconds,
                "hydration_critical_s_sampled": item.critical_hydration_sampled_seconds,
                "travel_food_s_sampled": item.travel_food_sampled_seconds,
                "travel_water_s_sampled": item.travel_water_sampled_seconds,
                "unique_cells_sampled": len(item.spatial_samples),
                **{f"behavior_{name}_s_exact": behavior.get(name, 0.0) for name in (
                    "exploration", "travel", "eating", "drinking", "resting", "idle"
                )},
            })
    return rows


def _spatial_rows(run: ScenarioRun) -> list[dict[str, object]]:
    rows = []
    for item in run.checkpoints[-1].result.individuals:
        for cell_index, count in item.spatial_samples:
            rows.append({
                "scenario": run.scenario,
                "seed": run.seed,
                "creature_id": item.creature_id,
                "cell_index": cell_index,
                "sample_count": count,
                "sample_fraction": count / item.sample_count,
            })
    return rows


def _water_rows(run: ScenarioRun) -> list[dict[str, object]]:
    rows = []
    for item in run.checkpoints[-1].result.individuals:
        for water_body_id, count in item.water_body_samples:
            rows.append({
                "scenario": run.scenario,
                "seed": run.seed,
                "creature_id": item.creature_id,
                "water_body_id": water_body_id,
                "drinking_samples_estimated": count,
            })
    return rows


def _sum_behavior(individuals: Iterable[object]) -> dict[str, float]:
    totals: dict[str, float] = {}
    for item in individuals:
        for name, seconds in item.behavior_seconds:
            totals[name] = totals.get(name, 0.0) + seconds
    return totals


def _canonical_hash(world: WorldState) -> str:
    payload = json.dumps(
        world.to_dict(),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _value_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()


def _write_json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _write_csv(path: Path, rows: Iterable[dict[str, object]]) -> None:
    materialized = list(rows)
    if not materialized:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(materialized[0]))
        writer.writeheader()
        writer.writerows(materialized)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("validate", "pilot", "normal", "limited"))
    parser.add_argument("--output", type=Path, default=Path("docs/phase25/data"))
    parser.add_argument("--days", type=int)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--fraction", type=float)
    args = parser.parse_args()

    if args.mode == "validate":
        validation = validate_observer_equivalence(
            seed=args.seed,
            days=args.days or 1,
            output_root=args.output,
        )
        if not validation.equivalent:
            raise SystemExit("observer changed canonical simulation state")
        return

    if args.mode == "pilot":
        for fraction in (0.50, 0.25):
            run_scenario(
                f"pilot-{int(fraction * 100)}pct",
                7,
                args.days or 7,
                (1, 7),
                args.output,
                retained_fraction=fraction,
            )
        return
    seeds = (1, 7, 42) if args.mode in {"normal", "limited"} else (args.seed,)
    days = args.days or (30 if args.mode in {"normal", "limited"} else 1)
    fraction = args.fraction if args.mode == "limited" else 1.0
    if args.mode == "limited" and fraction is None:
        parser.error("--fraction is required for limited mode")
    checkpoints = tuple(day for day in (1, 7, 30) if day <= days)
    for seed in seeds:
        run_scenario(
            args.mode,
            seed,
            days,
            checkpoints,
            args.output,
            retained_fraction=fraction,
        )


if __name__ == "__main__":
    main()
