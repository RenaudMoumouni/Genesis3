from pydantic import ConfigDict, Field

from genesis.protocol.ecosystem import SnapshotModel


class CreatureSnapshotModel(SnapshotModel):
    model_config = ConfigDict(allow_inf_nan=False)


class SpeciesSnapshot(CreatureSnapshotModel):
    id: str
    display_name: str


class CreaturePoseSnapshot(CreatureSnapshotModel):
    id: str
    x_m: float
    z_m: float
    heading_rad: float
    speed_m_s: float = Field(ge=0)
    behavior: str
    alive: bool
    death_tick: int | None = Field(default=None, ge=0)


class CreaturePoseSectionSnapshot(CreatureSnapshotModel):
    revision: int = Field(ge=0)
    tick_count: int = Field(ge=0)
    items: list[CreaturePoseSnapshot]


class CreatureStatusSnapshot(CreatureSnapshotModel):
    id: str
    energy: float = Field(ge=0, le=1)
    hydration: float = Field(ge=0, le=1)
    stamina: float = Field(ge=0, le=1)
    health: float = Field(ge=0, le=1)
    hunger: float = Field(ge=0, le=1)
    thirst: float = Field(ge=0, le=1)
    consumed_food_kg: float = Field(ge=0)
    death_cause: str | None = None


class CreatureStatusSectionSnapshot(CreatureSnapshotModel):
    revision: int = Field(ge=0)
    tick_count: int = Field(ge=0)
    items: list[CreatureStatusSnapshot]


class CreatureSummarySnapshot(CreatureSnapshotModel):
    revision: int = Field(ge=0)
    population_count: int = Field(ge=0)
    alive_count: int = Field(ge=0)
    dead_count: int = Field(ge=0)
    total_food_kg: float = Field(ge=0)
    total_distance_m: float = Field(ge=0)
    successful_drinks: int = Field(ge=0)
    failed_plans: int = Field(ge=0)
    stuck_detections: int = Field(ge=0)
    behavior_seconds: dict[str, float]


class CreatureModuleSnapshot(CreatureSnapshotModel):
    schema_version: int = Field(default=1, alias="schema")
    revision: int = Field(ge=0)
    pose_revision: int = Field(ge=0)
    status_revision: int = Field(ge=0)
    species: list[SpeciesSnapshot] | None = None
    poses: CreaturePoseSectionSnapshot | None = None
    status: CreatureStatusSectionSnapshot | None = None
    summary: CreatureSummarySnapshot | None = None
