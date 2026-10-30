# Phase 1 Ecology Correction Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove artificial nocturnal vegetation stress, validate hydrology and long-run behavior, and remove the diagonal finite-cloud artifact.

**Architecture:** Preserve the hourly grid update and split its existing factors into photosynthetic growth, physiological condition, maintenance respiration, and stress loss. Keep hydrology unchanged unless controlled evidence fails. Correct the existing local cloud primitive without a new rendering subsystem.

**Tech Stack:** Python 3.12, NumPy, pytest; Vue 3, TypeScript, Three.js, Vitest.

**Spec:** `docs/superpowers/specs/2026-10-30-phase1-ecology-correction-design.md`

## Global Constraints

- Python remains the sole ecological authority and deterministic for a seed.
- Preserve save schema, WebSocket v1, grid geography, three water bodies, and Low/Medium/High presets.
- Do not merge into `main` and do not implement creatures or Phase 2.
- Do not tune toward constant biomass or a predetermined long-run value.

## Review Focus

- Zero light must stop photosynthetic growth without making healthy cells stressed.
- Extreme temperature and prolonged drought must still reduce condition and biomass.
- Maintenance respiration must continue at night without recreating mass mortality.
- Existing serialized worlds must restore and continue exactly.
- The cloud fix must remove visible finite edges at both zero and nonzero cloud cover.

---

### Task 1: Separate vegetation fluxes

**Files:**
- Modify: `backend/genesis/modules/ecology.py`
- Test: `tests/test_ecology.py`

**Interfaces:**
- Consumes: existing `EcologyGrid.advance_vegetation(weather, solar_light, elapsed_sim_seconds)`.
- Produces: unchanged public API and serialized fields; `plant_condition` excludes normal darkness.

- [ ] Add failing tests for zero night growth, maintenance respiration, no generalized night stress, prolonged drought degradation, favorable growth, and extreme-temperature stress.
- [ ] Run the focused tests and confirm failures describe the current light/stress coupling.
- [ ] Change growth to multiply by `solar_light`; compute condition from temperature, moisture, and fertility; retain maintenance `0.00005/h` and stress-loss `0.002/h` coefficients.
- [ ] Run `python -m pytest tests/test_ecology.py tests/test_world.py -q` and commit.

### Task 2: Validate hydrology and long runs

**Files:**
- Test: `tests/test_ecology.py`
- Modify only if evidence requires: `backend/genesis/modules/ecology.py`
- Create: `docs/phase1-ecology-correction-results.md`

**Interfaces:**
- Consumes: corrected grid rules from Task 1.
- Produces: controlled dry/rain validation and daily multi-seed 30/90-day measurements.

- [ ] Add failing prolonged dry/rain tests before any hydrology production change.
- [ ] Run controlled sensitivity experiments for precipitation, evapotranspiration, drainage, and shore recharge.
- [ ] Keep coefficients if tests show directional bounded behavior; otherwise make only the evidenced coefficient change and prove it RED→GREEN.
- [ ] Run seeds 1, 7, and 42 for 30 and 90 days; record daily stress, biomass, moisture, and growth/loss estimates.
- [ ] Verify save/restore exactness and commit tests plus results.

### Task 3: Remove the finite cloud edge

**Files:**
- Modify: `frontend/src/scene/WeatherEffects.ts`
- Test: `frontend/src/scene/WeatherEffects.test.ts`
- Create: `docs/screenshots/phase1/night-clouds-after.png`
- Create: `docs/screenshots/phase1/day-clouds-after.png`

**Interfaces:**
- Consumes: existing `createWeatherEffects` and weather snapshots.
- Produces: same effect lifecycle and particle budgets with a radial, zero-at-clear cloud layer.

- [ ] Add failing tests proving zero cloud cover hides the layer and the geometry/fade is radial rather than a finite square.
- [ ] Confirm the existing screenshot/code A side identifies the square cloud edge.
- [ ] Implement the minimal radial layer and opacity mapping; preserve update/disposal behavior.
- [ ] Run focused and full frontend tests, build, capture matching day/night browser views, and commit.

### Task 4: Final verification

**Files:**
- Modify: `docs/phase1-ecology-correction-results.md`

- [ ] Run the complete backend and frontend suites and production build.
- [ ] Re-run 30/90-day multi-seed diagnostics and confirm finite bounded state and deterministic save continuation.
- [ ] Inspect Git status, protocol diff, captures, and performance results; perform the required whole-branch self-review.
- [ ] Commit the final report without merging.
