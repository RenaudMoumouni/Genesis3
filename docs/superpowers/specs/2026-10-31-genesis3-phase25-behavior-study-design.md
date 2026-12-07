# Genesis 3 Phase 2.5 Behavior Study Design

## Intent

Measure the existing ten-deer rule controller before reproduction, genetics,
or neural control. Results must distinguish exact engine counters, sampled
observations, estimates, and explanatory hypotheses.

## Approved approach

An external headless observer reads authoritative world state every 100 ticks
(six simulated minutes). It does not enter the simulation tick path, consume
RNG, alter saves, or change biological, ecological, navigation, or timing
rules. It keeps compact aggregates rather than a complete tick log.

Normal experiments use seeds 1, 7, and 42 in continuous 30-day runs, with
checkpoints at days 1, 7, and 30. Limited-resource pilots use seed 7 for seven
days with 50% and 25% of accessible biomass remaining. Reduction occurs at
tick zero after spawn through `EcologyGrid.consume_resources()` so biomass and
resource arrays remain canonical. Only methodologically valid, informative
pilot conditions proceed to 30-day paired runs with the three approved seeds.

## Outputs

The study exports compact CSV tables for checkpoints, individuals, daily
physiology, behavior, and spatial occupancy; JSON run metadata; wall and CPU
timings; SVG charts; and a Markdown report. Exact values include cumulative
behavior seconds, food, distance, drinks, deaths, and ecology arrays. Critical
episodes, purpose-specific travel, cell occupancy, and water-body use are
sampled or estimated and must be labelled accordingly.

## Constraints

- Python remains authoritative; the observer is read-only after scenario setup.
- No biological coefficients, controller decisions, cadence, RNG, save schema,
  WebSocket contract, reproduction, genetics, or learning changes.
- Validation compares canonical final world JSON with and without observation.
- Long runs stop if validation mutates state or pilots expose invalid resource
  state, non-finite data, or an observer-induced methodological bias.

## Pilot selection

A limited condition merits a long run when its requested initial resource
fraction is achieved, invariants remain valid, resources remain non-zero, and
at least one predeclared indicator differs by 10% or more from the paired
normal seed-7 checkpoint: food intake, critical energy duration, travel time,
distance, or remaining accessible resource. Mortality alone is not sufficient.
