# Phase 2.5 Observer Validation

## Method

Seed 7 was advanced for one standard simulated day (24,000 ticks) once through
the direct `WorldState.run_ticks()` path and once in 100-tick chunks with the
external observer. Canonical JSON includes the clock, weather, ecology,
creatures, routes, counters, and RNG state. Three real repetitions were made;
the third added direct timing around observation calls.

## Equivalence gate

| Check | Result |
| --- | --- |
| Canonical state SHA-256 | `345f2646e0e403639bc685ab2fe15d0fbaf8960914b3dc2e2bf0e283928b569e` |
| Creature RNG SHA-256 | `e21c5d2118e69c2bba39899f95712ea8b982c364a1fbf0e83291efd7a2653edb` |
| Direct versus observed state | Exact match in all repetitions |
| Direct versus observed RNG | Exact match in all repetitions |
| Repeated scientific exports | Seven of seven byte-identical |
| NaN or infinite export values | None |

The observer therefore passes the mandatory non-interference gate. This is an
exact deterministic comparison, not a tolerance comparison.

## Cost

The instrumented repetition measured 8.266 s wall / 8.219 s CPU for the
observed trajectory. Calls to `observe()` and `finish()` consumed 0.0295 s wall
and 0.0156 s CPU: respectively 0.357% and 0.190% of the observed run.

Total direct and observed durations are not used to estimate overhead because
they run sequentially and are affected by CPU warm-up and Windows scheduling;
in all repetitions the second trajectory was faster. Direct call timing is the
unbiased cost measurement reported above.

## Measurement status

- Exact: canonical state, RNG, engine counters, food, distance, deaths,
  biomass, and resource arrays.
- Sampled: physiology, critical exposure, travel purpose, and cell occupancy
  every 100 ticks (six simulated minutes).
- Estimated: water-body use inferred from a drinking sample within one metre
  of the nearest canonical bank point.
