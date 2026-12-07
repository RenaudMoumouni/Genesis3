# Genesis 3 Phase 2.5 Behavior Study Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build and validate a read-only behavioral observer, run the approved normal and resource-limited experiments, and publish reproducible evidence.

**Architecture:** `behavior_observer.py` owns pure aggregation and exports; `run_behavior_study.py` owns scenario setup and chunked execution. The simulation engine remains untouched. Compact CSV/JSON/SVG artifacts feed a Markdown report.

**Tech Stack:** Python 3.12 standard library, NumPy, existing Genesis simulation APIs, pytest.

**Spec:** `docs/superpowers/specs/2026-10-31-genesis3-phase25-behavior-study-design.md`

## Global Constraints

- Sample every 100 ticks; never log every tick.
- Do not change biology, ecology equations, decisions, cadence, RNG, saves, or WebSocket v1.
- Use seeds 1, 7, and 42 and continuous runs for 1/7/30-day checkpoints.
- Label every output field as exact, sampled, or estimated in the report schema.
- Stop before long runs if observer equivalence or pilot validity fails.

## Review Focus

- Sampling must not consume RNG or mutate any world object.
- Resource reduction must preserve canonical biomass/resource equality.
- Death and partial final sampling windows must not corrupt exposure durations.
- Repeated exports must have stable ordering and byte-identical content.
- Wall-time suspension must be visible through separate process CPU timing.

---

### Task 1: Pure observer and compact aggregates

**Files:**
- Create: `backend/tools/behavior_observer.py`
- Create: `tests/test_behavior_observer.py`

**Interfaces:**
- Produces: `BehaviorObserver(sample_ticks: int = 100)`, `observe(world)`, `finish(world)`, and immutable `StudyResult` export records.

- [ ] Write failing tests for non-mutation, threshold episode accounting, behavior-purpose classification, spatial cell counts, bank attribution, stable ordering, and invalid sample cadence.
- [ ] Run `pytest tests/test_behavior_observer.py -v` and confirm RED.
- [ ] Implement the smallest read-only observer using existing `CreatureState`, `CreatureStats`, geography, bank points, and ecology arrays.
- [ ] Run the focused tests and confirm GREEN.
- [ ] Commit `feat: add read-only behavior observer`.

### Task 2: Scenario runner and exports

**Files:**
- Create: `backend/tools/run_behavior_study.py`
- Create: `tests/test_behavior_study_runner.py`

**Interfaces:**
- Consumes: `BehaviorObserver`.
- Produces: `reduce_accessible_resources(world, retained_fraction)`, `run_scenario(...)`, CSV/JSON writers, and CLI modes `validate`, `pilot`, `normal`, `limited`.

- [ ] Write failing tests for 50%/25% canonical reduction, continuous checkpoints, deterministic exports, finite values, and wall/CPU timing fields.
- [ ] Run the runner tests and confirm RED.
- [ ] Implement chunked 100-tick execution and compact checkpoint, daily, individual, spatial, and metadata exports.
- [ ] Run observer and runner tests and confirm GREEN.
- [ ] Commit `feat: add reproducible behavior study runner`.

### Task 3: Observer equivalence gate

**Files:**
- Modify: `tests/test_behavior_study_runner.py`
- Create: `docs/phase25/validation.md`

**Interfaces:**
- Consumes: CLI `validate --seed 7 --days 1`.
- Produces: canonical SHA-256 hashes and observer overhead measurements.

- [ ] Add a test comparing canonical final JSON with direct and observed chunked execution.
- [ ] Run the one-day validation twice and require byte-identical state and exports.
- [ ] Record RNG equality, wall/CPU overhead, aggregate invariants, and export validation.
- [ ] Stop if equivalence fails; otherwise commit `test: validate behavior observer equivalence`.

### Task 4: Resource pilots and selection gate

**Files:**
- Create: `docs/phase25/data/pilot-*.csv`
- Create: `docs/phase25/pilots.md`

**Interfaces:**
- Consumes: CLI `pilot`, seed 7, seven days, retained fractions 0.50 and 0.25.
- Produces: pilot comparison and explicit selection decision from the approved criteria.

- [ ] Run the paired normal seed-7 seven-day reference and both pilots once each.
- [ ] Verify finite/bounded state, canonical resource arrays, survival, critical episodes, movement, consumption, and navigation failures.
- [ ] Apply the predeclared 10% multi-indicator selection rule; do not select on mortality alone.
- [ ] Stop and report if methodology is invalid; otherwise commit `data: record limited-resource pilots`.

### Task 5: Approved 30-day experiments

**Files:**
- Create: `docs/phase25/data/normal-*.csv`
- Create: `docs/phase25/data/limited-*.csv`
- Create: `docs/phase25/data/run-metadata.json`

**Interfaces:**
- Consumes: validated observer and selected pilot fraction(s).
- Produces: paired 1/7/30-day results for seeds 1, 7, and 42.

- [ ] Run each normal seed as one continuous 30-day trajectory.
- [ ] Run each retained limited condition with the same seeds and checkpoints.
- [ ] Verify invariants, deterministic metadata, and complete output coverage after each run.
- [ ] Commit `data: add phase 25 behavior experiments`.

### Task 6: Analysis, charts, and final verification

**Files:**
- Create: `backend/tools/report_behavior_study.py`
- Create: `tests/test_behavior_study_report.py`
- Create: `docs/phase25/*.svg`
- Create: `docs/phase25/report.md`

**Interfaces:**
- Consumes: experiment CSV/JSON outputs.
- Produces: deterministic Markdown tables and lightweight SVG charts without a runtime dependency.

- [ ] Write failing tests for stable table ordering, fact/estimate/hypothesis labels, and valid SVG output.
- [ ] Implement survival, behavior, individual, physiology, food, biomass, spatial, water-use, and navigation comparisons.
- [ ] Run focused tests, then `pytest tests -q`, frontend tests, and production build.
- [ ] Review every causal statement and downgrade unsupported claims to hypotheses.
- [ ] Commit `docs: publish phase 25 behavior study` and leave the branch unmerged and unpushed.
