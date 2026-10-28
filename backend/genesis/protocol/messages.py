from typing import Literal, Optional
from pydantic import BaseModel

PROTOCOL_VERSION = 1


class WorldStateMsg(BaseModel):
    type: str = "world_state"
    protocol: int = PROTOCOL_VERSION
    clock: dict
    modules: dict
    speed: float
    paused: bool


class CommandMsg(BaseModel):
    type: str = "command"
    protocol: int = PROTOCOL_VERSION
    action: Literal["pause", "resume", "set_speed"]
    value: Optional[float] = None


class ErrorMsg(BaseModel):
    type: str = "error"
    protocol: int = PROTOCOL_VERSION
    message: str


def parse_client_message(data: dict) -> CommandMsg:
    if data.get("type") != "command":
        raise ValueError(f"Unknown message type: {data.get('type')}")
    if data.get("protocol") != PROTOCOL_VERSION:
        raise ValueError(f"Unsupported protocol version: {data.get('protocol')}")
    return CommandMsg(**data)
