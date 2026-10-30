import math

import pytest

from genesis.protocol.ecosystem import EcosystemModuleSnapshot
from genesis.simulation.engine import SimulationEngine


def test_full_ecosystem_snapshot_is_finite_and_geographically_complete():
    engine = SimulationEngine(seed=42)
    state = engine.get_network_state(include_static=True, include_dynamic=True)
    snapshot = EcosystemModuleSnapshot.model_validate(state["modules"]["ecosystem"])

    assert snapshot.schema_version == 1
    assert snapshot.revision >= 0
    assert snapshot.spatial is not None
    spatial = snapshot.spatial
    assert (spatial.width, spatial.height, spatial.cell_size_m) == (40, 40, 5)
    assert (spatial.min_x, spatial.min_z) == (-100, -100)
    assert spatial.static is not None
    assert spatial.dynamic is not None
    assert len(spatial.static.biome_id) == 1600
    assert len(spatial.static.water_fraction) == 1600
    assert len(spatial.dynamic.soil_moisture) == 1600
    assert len(spatial.dynamic.biomass_kg_m2) == 1600
    assert all(
        math.isfinite(value)
        for values in (
            spatial.static.water_fraction,
            spatial.dynamic.soil_moisture,
            spatial.dynamic.biomass_kg_m2,
        )
        for value in values
    )
    assert snapshot.summary.revision == spatial.dynamic.revision
    assert snapshot.summary.patch_revision == spatial.dynamic.revision // 2
    assert all(patch.id.startswith("plant:") for patch in snapshot.summary.resource_patches)
    terrestrial = [
        value for value, biome in zip(spatial.dynamic.soil_moisture, spatial.static.biome_id)
        if biome != 0
    ]
    assert snapshot.summary.mean_soil_moisture == pytest.approx(
        sum(terrestrial) / len(terrestrial),
    )


def test_dynamic_snapshot_references_static_revision_without_repeating_static_arrays():
    engine = SimulationEngine(seed=7)
    full = engine.get_network_state(include_static=True, include_dynamic=True)
    engine.run_headless(1000)
    dynamic = engine.get_network_state(include_dynamic=True)

    first = full["modules"]["ecosystem"]
    second = dynamic["modules"]["ecosystem"]
    assert second["spatial"]["staticRevision"] == first["spatial"]["staticRevision"]
    assert "static" not in second["spatial"]
    assert second["spatial"]["dynamic"]["revision"] > first["spatial"]["dynamic"]["revision"]


def test_compact_snapshot_excludes_internal_save_state():
    engine = SimulationEngine(seed=3)
    snapshot = engine.get_network_state()["modules"]["ecosystem"]

    assert "spatial" not in snapshot
    assert "rng_state" not in str(snapshot)
    assert "accumulator" not in str(snapshot)

