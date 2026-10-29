import pytest
from httpx import AsyncClient, ASGITransport
from fastapi.testclient import TestClient

from genesis.main import EcosystemBroadcastGate, app
from genesis.simulation.engine import SimulationEngine


@pytest.mark.asyncio
async def test_health_endpoint():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert "genesis" in data["name"].lower()
        assert "version" in data


@pytest.mark.asyncio
async def test_app_starts():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/")
        assert resp.status_code == 200


def test_websocket_initial_state_contains_coherent_full_ecosystem_snapshot():
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as websocket:
            message = websocket.receive_json()

    ecosystem = message["modules"]["ecosystem"]
    assert ecosystem["spatial"]["static"]["revision"] == ecosystem["spatial"]["staticRevision"]
    assert ecosystem["spatial"]["dynamic"]["revision"] == ecosystem["revision"]


def test_ecosystem_broadcast_gate_coalesces_revisions_for_one_second():
    gate = EcosystemBroadcastGate()

    assert gate.include_dynamic(revision=1, now=0.0)
    assert not gate.include_dynamic(revision=1, now=1.0)
    assert not gate.include_dynamic(revision=2, now=0.9)
    assert gate.include_dynamic(revision=3, now=1.0)
    assert not gate.include_dynamic(revision=3, now=5.0)


def test_network_projection_does_not_mutate_simulation_state():
    engine = SimulationEngine(seed=9)
    before = engine.get_state()

    engine.get_network_state(include_static=True, include_dynamic=True)
    engine.get_network_state()

    assert engine.get_state() == before
