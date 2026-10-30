from pydantic import BaseModel, ConfigDict, Field


def _camel(name: str) -> str:
    first, *rest = name.split("_")
    return first + "".join(part.title() for part in rest)


class SnapshotModel(BaseModel):
    model_config = ConfigDict(alias_generator=_camel, populate_by_name=True, extra="ignore")


class WeatherSnapshot(SnapshotModel):
    revision: int = Field(ge=0)
    regime: str
    temperature_c: float
    relative_humidity: float
    cloud_cover: float
    precipitation_mm_h: float
    wind_speed_m_s: float
    wind_direction_rad: float
    storm_intensity: float
    lightning_event_id: int = Field(ge=0)


class EcosystemSummarySnapshot(SnapshotModel):
    revision: int = Field(ge=0)
    day_index: int = Field(ge=0)
    last_tick: int = Field(ge=0)
    mean_soil_moisture: float
    min_soil_moisture: float
    max_soil_moisture: float
    total_biomass_kg: float
    stressed_cell_count: int = Field(ge=0)
    resource_rich_cell_count: int = Field(ge=0)
    biome_cell_counts: dict[str, int]
    patch_revision: int = Field(ge=0)
    resource_patches: list["ResourcePatchSnapshot"]


class ResourcePatchSnapshot(SnapshotModel):
    id: str
    centroid_x: float
    centroid_z: float
    area_m2: float = Field(gt=0)
    resource_kg: float = Field(ge=0)
    condition: float = Field(ge=0, le=1)


class StaticSpatialSnapshot(SnapshotModel):
    revision: int = Field(ge=0)
    biome_id: list[int]
    water_fraction: list[float]
    shore_influence: list[float]
    fertility: list[float]


class DynamicSpatialSnapshot(SnapshotModel):
    revision: int = Field(ge=0)
    soil_moisture: list[float]
    biomass_kg_m2: list[float]
    plant_condition: list[float]
    resource_kg: list[float]


class SpatialSnapshot(SnapshotModel):
    static_revision: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    cell_size_m: float = Field(gt=0)
    min_x: float
    min_z: float
    static: StaticSpatialSnapshot | None = None
    dynamic: DynamicSpatialSnapshot | None = None


class EcosystemModuleSnapshot(SnapshotModel):
    schema_version: int = Field(default=1, alias="schema")
    revision: int = Field(ge=0)
    weather: WeatherSnapshot
    summary: EcosystemSummarySnapshot
    spatial: SpatialSnapshot | None = None
