"""Compare deterministic headless throughput with different creature loads."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from genesis.simulation.config import SimulationConfig
from genesis.simulation.world import WorldState


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=1)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    if args.days <= 0:
        parser.error("--days must be positive")

    ticks = args.days * 24_000
    for label, population in (("disabled", 10), ("zero", 0), ("one", 1), ("ten", 10)):
        started = time.perf_counter()
        world = WorldState(
            seed=args.seed,
            config=SimulationConfig(creature_population=max(1, population)),
        )
        initialization_seconds = time.perf_counter() - started
        if label == "disabled":
            world.creatures.advance = lambda *_: None
        elif population == 0:
            world.creatures.creatures.clear()
            world.creatures.stats = world.creatures._statistics()

        started = time.perf_counter()
        world.run_ticks(ticks)
        elapsed_seconds = time.perf_counter() - started
        print(json.dumps({
            "case": label,
            "population": population,
            "ticks": ticks,
            "initialization_seconds": initialization_seconds,
            "elapsed_seconds": elapsed_seconds,
            "ticks_per_second": ticks / elapsed_seconds,
        }), flush=True)


if __name__ == "__main__":
    main()
