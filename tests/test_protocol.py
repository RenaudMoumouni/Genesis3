import pytest
from genesis.protocol.messages import (
    WorldStateMsg, CommandMsg, parse_client_message, PROTOCOL_VERSION
)


def test_protocol_version_present():
    assert PROTOCOL_VERSION == 1


def test_world_state_msg_serialization():
    msg = WorldStateMsg(
        clock={"tick_count": 10, "time": 0.5, "seed": 42, "tick_rate": 20.0, "rng_state": {}},
        modules={},
        speed=1.0,
        paused=False,
    )
    data = msg.model_dump()
    assert data["type"] == "world_state"
    assert data["protocol"] == PROTOCOL_VERSION


def test_world_state_v1_remains_compatible_with_optional_ecosystem_module():
    legacy = WorldStateMsg(
        clock={}, modules={}, speed=1.0, paused=False,
    ).model_dump()
    extended = WorldStateMsg(
        clock={},
        modules={"ecosystem": {"schema": 1, "futureField": "ignored"}},
        speed=1.0,
        paused=False,
    ).model_dump()

    assert legacy["protocol"] == extended["protocol"] == 1
    assert legacy["modules"] == {}
    assert extended["modules"]["ecosystem"]["futureField"] == "ignored"


def test_world_state_v1_remains_compatible_with_optional_creature_module():
    extended = WorldStateMsg(
        clock={},
        modules={"creatures": {"schema": 1, "futureField": "ignored"}},
        speed=1.0,
        paused=False,
    ).model_dump()

    assert extended["protocol"] == 1
    assert extended["modules"]["creatures"]["futureField"] == "ignored"


def test_parse_pause_command():
    raw = {"type": "command", "action": "pause", "protocol": 1}
    cmd = parse_client_message(raw)
    assert isinstance(cmd, CommandMsg)
    assert cmd.action == "pause"


def test_parse_resume_command():
    raw = {"type": "command", "action": "resume", "protocol": 1}
    cmd = parse_client_message(raw)
    assert cmd.action == "resume"


def test_parse_set_speed_command():
    raw = {"type": "command", "action": "set_speed", "protocol": 1, "value": 2.0}
    cmd = parse_client_message(raw)
    assert cmd.action == "set_speed"
    assert cmd.value == 2.0


def test_parse_set_speed_requires_value():
    with pytest.raises(ValueError):
        parse_client_message({"type": "command", "action": "set_speed", "protocol": 1})


@pytest.mark.parametrize("value", [float("nan"), float("inf"), 0, -1])
def test_parse_set_speed_rejects_invalid_value(value):
    with pytest.raises(ValueError):
        parse_client_message({
            "type": "command",
            "action": "set_speed",
            "protocol": 1,
            "value": value,
        })


def test_parse_invalid_rejects():
    with pytest.raises(ValueError):
        parse_client_message({"type": "unknown"})


def test_parse_wrong_protocol_rejects():
    with pytest.raises(ValueError):
        parse_client_message({"type": "command", "action": "pause", "protocol": 999})
