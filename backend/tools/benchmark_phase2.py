"""Measure cumulative Phase 2 throughput without imposing a target."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genesis.simulation.world import WorldState


TICKS_PER_DAY = 24_000


def validate_checkpoints(days: list[int]) -> list[int]:
    if not days or any(day <= 0 for day in days) or days != sorted(set(days)):
        raise ValueError("checkpoints must be unique positive days in ascending order")
    return days


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", nargs="+", type=int, default=[1, 7, 30, 90])
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    try:
        checkpoints = validate_checkpoints(args.days)
    except ValueError as error:
        parser.error(str(error))

    ecosystem = WorldState(seed=args.seed)
    ecosystem.creatures.advance = lambda *_args: None
    phase2 = WorldState(seed=args.seed)
    elapsed_ecosystem = 0.0
    elapsed_phase2 = 0.0
    cpu_ecosystem = 0.0
    cpu_phase2 = 0.0
    previous_day = 0

    for day in checkpoints:
        interval_ticks = (day - previous_day) * TICKS_PER_DAY

        started = time.perf_counter()
        started_cpu = time.process_time()
        ecosystem.run_ticks(interval_ticks)
        elapsed_ecosystem += time.perf_counter() - started
        cpu_ecosystem += time.process_time() - started_cpu

        started = time.perf_counter()
        started_cpu = time.process_time()
        phase2.run_ticks(interval_ticks)
        interval_phase2 = time.perf_counter() - started
        interval_cpu_phase2 = time.process_time() - started_cpu
        elapsed_phase2 += interval_phase2
        cpu_phase2 += interval_cpu_phase2

        total_ticks = day * TICKS_PER_DAY
        print(json.dumps({
            "seed": args.seed,
            "population": 10,
            "day": day,
            "ticks": total_ticks,
            "elapsed_seconds": elapsed_phase2,
            "ticks_per_second": total_ticks / elapsed_phase2,
            "interval_ticks_per_second": interval_ticks / interval_phase2,
            "cpu_seconds": cpu_phase2,
            "cpu_ticks_per_second": total_ticks / cpu_phase2,
            "interval_cpu_ticks_per_second": interval_ticks / interval_cpu_phase2,
            "ecosystem_elapsed_seconds": elapsed_ecosystem,
            "ecosystem_cpu_seconds": cpu_ecosystem,
            "seconds_per_tick_per_creature": (
                (elapsed_phase2 - elapsed_ecosystem) / total_ticks / 10
            ),
            "cpu_seconds_per_tick_per_creature": (
                (cpu_phase2 - cpu_ecosystem) / total_ticks / 10
            ),
        }), flush=True)
        previous_day = day


if __name__ == "__main__":
    main()
