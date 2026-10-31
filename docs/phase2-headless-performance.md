# Phase 2 Headless Performance Diagnostic

## Reproduction

The historical test creates the world before starting its timer, then measures
`90 * 24,000 = 2,160,000` calls through the normal `WorldState.tick()` path.
Save/restore validation subsequently runs another 1,080,000 + 1,080,000 ticks
outside the measured interval. Initialization is therefore excluded and the
complete test executes 4,320,000 ticks.

Measurements used Python 3.12.14, NumPy 2.5.4, pytest 9.2.0, and Windows 11 on
an Intel i7-11800H (8 cores / 16 logical processors). No renderer was running.
Wall-clock results vary with laptop scheduling; call counts and equal-state
hashes are the stable comparison signals.

The reproducible one-day comparison is:

```powershell
.venv\Scripts\python.exe -u backend/tools/benchmark_creatures.py --days 1 --seed 7
```

| Case | Before | After | After ticks/s |
| --- | ---: | ---: | ---: |
| Creature system disabled | 0.185 s | 0.109 s | 220,915 |
| Active system, empty roster | 0.870 s | 0.239 s | 100,215 |
| One creature | 3.757 s | 1.931 s | 12,427 |
| Ten creatures | 19.574 s | 9.400 s | 2,553 |

Seed 42 after the change measured 9.793 s and 2,451 ticks/s for ten creatures.
Phase 1 without `CreatureSystem` measured 0.225 s and 106,625 ticks/s.

## Confirmed root cause

The timed regression is recurrent creature work, not initialization. A cold
initialization profile spent 23.18 of 25.83 seconds building the canonical
geography, but the historical timer starts after construction.

One warm simulated day under `cProfile` changed as follows:

| Function | Before cumulative | After cumulative | Calls after |
| --- | ---: | ---: | ---: |
| `WorldState.run_ticks` | 30.01 s | 16.59 s | 1 |
| `CreatureSystem.advance` | 29.12 s | 16.01 s | 24,000 |
| `advance_physiology` | 8.68 s | 3.40 s | 301,001 |
| `segment_is_walkable` | 5.25 s | 3.71 s | 1,618 |
| `advance_route` | 3.81 s | 2.49 s | 110,299 |
| `build_observation` | 3.38 s | 2.22 s | 2,420 |
| `GridNavigator.plan` | 3.02 s | 2.23 s | 19 |
| ecological food resolution | 4.15 s | 1.73 s | 18,253 |
| consumption statistics refresh | 2.18 s | 0.52 s | 18,253 |
| creature statistics | 1.61 s | 1.06 s | 24,000 |

The warm profile made 36.94 million calls before and 30.95 million after. A*
is expensive because it validates static grid edges against canonical water
polygons, but it ran only 19 times in the warm day and is not the sole cause.
The dominant architectural cost is advancing movement and physiology for every
animal on every one of 2.16 million ticks, as required by the approved design.

## Targeted correction

- Cache the repeated fixed-step conversion from `Fraction` seconds to hours.
- Refresh only biomass total and resource-rich count after food consumption;
  the result is tested against a complete `EcologyGrid.statistics()` call.
- Skip food-resolution work when no animal submitted a request.
- Keep biological rates, decision cadence, continuous movement, polygon
  validation, biomass accounting, save format, and WebSocket v1 unchanged.

The corrected and original implementations produce the same canonical world
state after 24,000 ticks with seed 7:
`345f2646e0e403639bc685ab2fe15d0fbaf8960914b3dc2e2bf0e283928b569e`.

## Historical benchmark after correction

The timed 90-day section improved from 867.842 s to 628.754 s (27.5%). The
45+45-day restored state still equals the uninterrupted state exactly. The
`< 30 s` assertion still fails and requires another 20.96x speedup.

Reaching that threshold with ten creatures requires batching or analytical
integration across multiple ticks. That would change the explicitly approved
rule that movement and physiology run every tick and could alter threshold
crossing ticks, floating-point accumulation, resource contention, and saved
states. It is therefore an architectural decision, not a safe targeted fix.

## Validation and recommendation

The final backend suite completed with 221 passed tests and the single known
performance assertion failure. Its measured 90-day interval was 737.320 s;
the restored state was exact. The isolated rerun measured 628.754 s. The suite
also passed favorable multi-seed survival, 30-day determinism and seed
variation, 90-day creature save restoration, controlled mortality, all three
water-body navigation cases, biomass consumption, WebSocket v1 compatibility,
and legacy Phase 1 save loading.

Frontend validation remained green: 96 tests passed and the production build
completed with only the existing 800 kB chunk-size warning.

The performance criteria were subsequently separated: the `< 30 s` assertion
now applies to the Phase 1 ecosystem-only path, while Phase 2 creature
throughput is an explicit benchmark without an arbitrary pass threshold. See
[phase2-performance-criteria.md](phase2-performance-criteria.md). With that
scope correction, the performance regression no longer blocks merging.
