# Phase 1 Ecology Correction Design

## Intent

Correct the demonstrated nocturnal stress artifact without changing the Phase 1 architecture. Python remains authoritative; saves, the WebSocket v1 payload, the 5 m grid, water geography, and frontend presets remain compatible.

## Selected model

The existing hourly vegetation update remains deterministic. Environmental condition is the minimum of temperature suitability, soil-moisture suitability, and fertility. Photosynthetic growth multiplies this condition by raw solar light, so it is zero at night. Loss is the sum of the existing maintenance respiration and the existing squared environmental-stress loss. Repeated adverse hours provide duration sensitivity without adding a second stress accumulator or save field.

Alternatives rejected: keeping light inside `plant_condition` preserves the bug; adding a new exposure-state array complicates saves before evidence requires it; targeting a constant biomass would calibrate to an aesthetic result rather than rules.

## Hydrology

Keep infiltration, evapotranspiration, drainage, and shore-recharge coefficients unchanged unless controlled dry/rain tests fail. Report the observed wet equilibrium as a calibration limitation rather than coupling it to the vegetation correction.

## Nocturnal sky

Use the existing screenshot as the A side. If inspection confirms the finite square cloud layer, replace it with a larger radial layer, make zero cloud cover fully transparent, and capture the same nocturnal view as the B side. No reflection or volumetric-cloud system is introduced.

## Validation

Add focused ecology and rendering tests, run multi-seed 30/90-day diagnostics with daily samples and flux accounting, verify exact save continuation and protocol tests, run full backend/frontend suites and production build, then inspect day/night rendering in a real browser. Do not merge or start Phase 2.
