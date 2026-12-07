from __future__ import annotations

import csv
import json
import math

import numpy as np
import pytest

from genesis.simulation.config import SimulationConfig
from genesis.simulation.world import WorldState
from tools.run_behavior_study import (
    reduce_accessible_resources,
    run_scenario,
    validate_observer_equivalence,
)


@pytest.mark.parametrize("retained", [0.50, 0.25])
def test_resource_reduction_preserves_canonical_biomass_resource_state(retained):
    world = WorldState(seed=7)
    before = float(np.sum(world.ecosystem.grid.resource_kg))

    reduction = reduce_accessible_resources(world, retained)

    grid = world.ecosystem.grid
    expected = grid.biomass_kg_m2 * 25 * np.choose(
        grid.geography.biome_id,
        [0.0, 0.5, 0.6, 0.2],
    )
    assert reduction.baseline_resource_kg == pytest.approx(before)
    assert reduction.initial_resource_kg == pytest.approx(before * retained)
    assert np.array_equal(grid.resource_kg, expected)
    assert world.creatures.stats.total_food_kg == 0


def test_scenario_uses_one_continuous_trajectory_and_writes_valid_exports(tmp_path):
    config = SimulationConfig(real_seconds_per_day=20)

    run = run_scenario(
        scenario="test-normal",
        seed=7,
        days=2,
        checkpoints=(1, 2),
        output_root=tmp_path,
        config=config,
    )

    assert [checkpoint.day for checkpoint in run.checkpoints] == [1, 2]
    assert [checkpoint.result.tick_count for checkpoint in run.checkpoints] == [400, 800]
    assert run.final_state_hash
    assert math.isfinite(run.wall_seconds) and run.wall_seconds >= 0
    assert math.isfinite(run.cpu_seconds) and run.cpu_seconds >= 0
    output = tmp_path / "test-normal-seed-7"
    for name in (
        "metadata.json",
        "timing.json",
        "checkpoints.csv",
        "individuals.csv",
        "spatial.csv",
        "measurements.csv",
    ):
        assert (output / name).is_file()
    with (output / "measurements.csv").open(newline="", encoding="utf-8") as handle:
        kinds = {row["measurement_type"] for row in csv.DictReader(handle)}
    assert kinds == {"exact", "sampled", "estimated"}


def test_repeated_scenario_has_identical_scientific_exports(tmp_path):
    config = SimulationConfig(real_seconds_per_day=20)
    first_root = tmp_path / "first"
    second_root = tmp_path / "second"

    first = run_scenario("repeat", 1, 1, (1,), first_root, config=config)
    second = run_scenario("repeat", 1, 1, (1,), second_root, config=config)

    assert first.final_state_hash == second.final_state_hash
    first_output = first_root / "repeat-seed-1"
    second_output = second_root / "repeat-seed-1"
    for name in ("metadata.json", "checkpoints.csv", "individuals.csv", "spatial.csv"):
        assert (first_output / name).read_bytes() == (second_output / name).read_bytes()
    timing = json.loads((first_output / "timing.json").read_text(encoding="utf-8"))
    assert set(timing) == {
        "wall_seconds",
        "cpu_seconds",
        "observer_wall_seconds",
        "observer_cpu_seconds",
    }
    assert 0 <= timing["observer_wall_seconds"] <= timing["wall_seconds"]
    assert 0 <= timing["observer_cpu_seconds"] <= timing["cpu_seconds"]


def test_runner_rejects_invalid_fraction_and_noncontinuous_checkpoints(tmp_path):
    world = WorldState(seed=7)
    for retained in (0, -0.1, 1.1, True):
        with pytest.raises(ValueError):
            reduce_accessible_resources(world, retained)
    with pytest.raises(ValueError):
        run_scenario("invalid", 7, 2, (2, 1), tmp_path)


def test_observer_validation_preserves_complete_state_and_rng(tmp_path):
    validation = validate_observer_equivalence(
        seed=7,
        days=1,
        output_root=tmp_path,
        config=SimulationConfig(real_seconds_per_day=20),
    )

    assert validation.equivalent
    assert validation.direct_state_hash == validation.observed_state_hash
    assert validation.direct_rng_hash == validation.observed_rng_hash
    assert math.isfinite(validation.direct_wall_seconds)
    assert math.isfinite(validation.observed_wall_seconds)
    payload = json.loads((tmp_path / "validation.json").read_text(encoding="utf-8"))
    assert payload["equivalent"] is True
