import math

import pytest
from pydantic import ValidationError

from genesis.main import CreatureBroadcastGate
from genesis.modules.creatures.state import DeathCause
from genesis.protocol.creatures import CreatureModuleSnapshot
from genesis.simulation.engine import SimulationEngine


def test_full_creature_snapshot_is_finite_complete_and_v1_compatible():
    engine = SimulationEngine(seed=42)

    state = engine.get_network_state(
        include_creature_static=True,
        include_creature_poses=True,
        include_creature_status=True,
    )
    raw = state["modules"]["creatures"]
    snapshot = CreatureModuleSnapshot.model_validate(raw)

    assert snapshot.schema_version == 1
    assert len(snapshot.species) == 1
    assert snapshot.species[0].id == "roe-deer"
    assert len(snapshot.poses.items) == 10
    assert len(snapshot.status.items) == 10
    assert snapshot.summary.population_count == 10
    assert snapshot.poses.revision == snapshot.pose_revision
    assert snapshot.status.revision == snapshot.status_revision
    assert all(
        math.isfinite(value)
        for pose in snapshot.poses.items
        for value in (pose.x_m, pose.z_m, pose.heading_rad, pose.speed_m_s)
    )


def test_compact_creature_snapshot_only_exposes_monotonic_revisions():
    engine = SimulationEngine(seed=3)

    compact = engine.get_network_state()["modules"]["creatures"]

    assert compact == {
        "schema": 1,
        "revision": 0,
        "poseRevision": 0,
        "statusRevision": 0,
    }


def test_creature_sections_can_be_requested_independently():
    engine = SimulationEngine(seed=7)

    poses = engine.get_network_state(include_creature_poses=True)["modules"]["creatures"]
    status = engine.get_network_state(include_creature_status=True)["modules"]["creatures"]

    assert "poses" in poses and "status" not in poses and "summary" not in poses
    assert "status" in status and "summary" in status and "poses" not in status
    assert "species" not in poses and "species" not in status


def test_dead_creatures_remain_in_pose_and_status_rosters():
    engine = SimulationEngine(seed=5)
    creature = next(iter(engine.world.creatures.creatures.values()))
    creature.alive = False
    creature.health = 0
    creature.behavior = type(creature.behavior).DEAD
    creature.death_tick = 12
    creature.death_cause = DeathCause.STARVATION

    raw = engine.get_network_state(
        include_creature_poses=True,
        include_creature_status=True,
    )["modules"]["creatures"]

    assert any(item["id"] == creature.id and not item["alive"] for item in raw["poses"]["items"])
    assert any(
        item["id"] == creature.id and item["deathCause"] == "starvation"
        for item in raw["status"]["items"]
    )


def test_creature_schema_rejects_non_finite_and_out_of_range_physiology():
    engine = SimulationEngine(seed=9)
    raw = engine.get_network_state(
        include_creature_static=True,
        include_creature_poses=True,
        include_creature_status=True,
    )["modules"]["creatures"]

    raw["poses"]["items"][0]["xM"] = math.nan
    with pytest.raises(ValidationError):
        CreatureModuleSnapshot.model_validate(raw)

    raw = engine.get_network_state(include_creature_status=True)["modules"]["creatures"]
    raw["status"]["items"][0]["energy"] = 2
    with pytest.raises(ValidationError):
        CreatureModuleSnapshot.model_validate(raw)


def test_creature_broadcast_gate_has_independent_pose_and_status_cadences():
    gate = CreatureBroadcastGate()

    assert gate.sections(pose_revision=1, status_revision=1, now=0.0) == (True, True)
    assert gate.sections(pose_revision=2, status_revision=2, now=0.05) == (False, False)
    assert gate.sections(pose_revision=3, status_revision=3, now=0.1) == (True, False)
    assert gate.sections(pose_revision=4, status_revision=4, now=1.0) == (True, True)
    assert gate.sections(pose_revision=4, status_revision=4, now=2.0) == (False, False)


def test_paused_unchanged_revisions_do_not_emit_creature_sections():
    gate = CreatureBroadcastGate()
    gate.sections(pose_revision=4, status_revision=4, now=0.0)

    assert gate.sections(pose_revision=4, status_revision=4, now=10.0) == (False, False)
