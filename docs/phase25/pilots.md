# Phase 2.5 Limited-Resource Pilots

## Protocol

The normal reference and the 50% and 25% retained-resource scenarios used seed
7 for one continuous seven-day trajectory each. Reduction happened after the
same deterministic spawn at tick zero through `EcologyGrid.consume_resources()`.
The canonical resource/biomass relation was verified by automated tests.

The predeclared 10% rule is exploratory, not a significance test. For positive
indicators, the comparison is:

`100 * abs(limited - normal) / abs(normal)`

If both values are zero, the difference is zero. If the normal value is zero
and the limited value is positive, the condition qualifies as a new critical
event. Resource availability is normalized to each condition's own initial
resource before comparison:

`retention = resource_day_7 / resource_initial`

`resource difference = 100 * abs(retention_limited - retention_normal) / retention_normal`

This prevents the imposed 50% or 75% initial reduction from mechanically
passing its own selection test. The other predeclared indicators are cumulative
food intake, sampled critical-energy duration, exact travel time, and exact
distance. Mortality is reported but is not sufficient for selection.

## Results at day 7

| Condition | Alive | Food (kg) | Distance (km) | Critical energy | Travel (h) | Resource retention | Largest selection difference |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | 10 | 162.908 | 73.592 | 0 s | 24.634 | 98.839% | reference |
| 50% retained | 10 | 162.908 | 73.592 | 0 s | 24.634 | 101.416% | 2.608% resource retention |
| 25% retained | 10 | 162.908 | 73.592 | 0 s | 24.634 | 100.956% | 2.142% resource retention |

All three conditions recorded 71 drinking episodes, three failed plans, no
stuck detection, and 165,240 sampled animal-seconds below the hydration trigger.
At individual level, maximum differences from normal were below
`2.5e-13` for mean energy, zero for mean hydration, and zero for distance.

The 50% and 25% pilots therefore produced the same controller trajectory as
normal to floating-point precision. Vegetation growth explains why normalized
resource retention can exceed 100%; the figures are net ecological state and
must not be attributed solely to animal consumption.

## Selection decision

Neither limited condition reaches 10% on any predeclared indicator. Both pilot
datasets are retained, but neither is selected for a 30-day limited-resource
experiment. Per the approved stop rule, long limited runs are suspended pending
explicit direction. This does not show that resource limitation has no effect;
it shows that uniformly retaining 25% or 50% leaves every occupied cell above
the current controller's binary `resource_kg > 0` perception boundary during
the seven-day pilot.

## Timing

| Condition | Wall time | CPU time | Observer CPU |
| --- | ---: | ---: | ---: |
| Normal | 214.89 s | 208.52 s | 0.59 s |
| 50% retained | 219.32 s | 213.11 s | 0.52 s |
| 25% retained | 200.30 s | 194.16 s | 0.63 s |

Observer CPU cost remained below 0.32% of total CPU time in every pilot.
