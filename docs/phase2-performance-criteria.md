# Phase 2 Performance Criteria

## Separate budgets

The historical `< 30 s` requirement applies only to 90 simulated days of the
Phase 1 ecosystem path. Creature updates are disabled, initialization is
excluded, and exact 45-day save/restore remains checked outside the timed
section. Run it explicitly with:

```powershell
.venv\Scripts\python.exe -m pytest tests/test_ecosystem_long_run.py -m benchmark -v
```

Phase 2 has no arbitrary pass threshold. Its reference benchmark advances one
deterministic ten-creature world and reports cumulative and interval throughput
at 1, 7, 30, and 90 days, plus wall/CPU cost per creature:

```powershell
.venv\Scripts\python.exe -u backend/tools/benchmark_phase2.py --days 1 7 30 90 --seed 7
```

## Initial reference

On the i7-11800H development machine, seed 7 measured 15.79 s / 1,520 ticks/s
at day 1, 77.35 s / 2,172 ticks/s at day 7, and 334.28 s / 2,154 ticks/s at
day 30. A one-day repeat with CPU instrumentation measured 13.69 wall seconds
and 13.59 CPU seconds. The 7-to-30-day interval sustained 2,149 ticks/s and the
estimated incremental cost stabilized near 45.7 microseconds per tick per
creature.

The valid isolated 90-day measurement at commit `51c5cbc` is 628.754 s. A later
cumulative run reported 2,608.96 wall seconds after Windows suspended or heavily
descheduled it for roughly 1,800 seconds; process CPU was only about 791 seconds,
so that wall sample is retained as invalid evidence rather than a regression.
The benchmark now reports both clocks to expose this condition.

The ecosystem-only checkpoint measured 14.68 seconds for 90 days, and the
historical pytest assertion and exact restoration passed. These numbers are an
initial reference, not a satisfactory long-term Phase 2 target.

## Test groups

- `pytest tests/`: functional tests; excludes `benchmark` and `longrun`.
- `pytest -m longrun`: deterministic multi-day survival and save validation.
- `pytest -m benchmark`: explicit wall-clock performance assertions.

Future work may cache static geometry validation, reduce loop allocations,
improve data structures, evaluate event or multi-cadence integration, and
profile larger populations. Any change must preserve biological invariants,
determinism, exact saves, polygon safety, and resource accounting.
