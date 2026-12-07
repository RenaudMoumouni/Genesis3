from genesis.simulation.clock import SimulationClock
from genesis.simulation.config import SimulationConfig
from genesis.modules.ecology import EcosystemSystem
from genesis.modules.creatures.system import CreatureSystem
from genesis.modules.geography import TerrainBounds, build_grid_geography, load_water_dataset


class WorldState:
    def __init__(
        self,
        seed: int,
        tick_rate: float | None = None,
        config: SimulationConfig | None = None,
    ):
        self.seed = seed
        self.clock = SimulationClock(seed=seed, tick_rate=tick_rate, config=config)
        self.modules: dict = {}
        water_dataset = load_water_dataset(self.clock.config.resolved_world_data_path)
        geography = build_grid_geography(water_dataset, self.config.cell_size_m, _world_bounds(self.config))
        self.ecosystem = EcosystemSystem(seed=seed, config=self.clock.config, geography=geography)
        self.creatures = CreatureSystem(
            seed,
            self.clock.config,
            geography,
            water_dataset,
            ecosystem=self.ecosystem,
        )

    @property
    def config(self) -> SimulationConfig:
        return self.clock.config

    @property
    def tick_count(self) -> int:
        return self.clock.tick_count

    @property
    def time(self) -> float:
        return self.clock.time

    def tick(self) -> None:
        self.clock.tick()
        self.ecosystem.advance(
            self.config.simulated_seconds_per_tick,
            self.tick_count,
            self.clock.day_fraction,
        )
        self.creatures.advance(
            self.config.simulated_seconds_per_tick,
            self.tick_count,
            self.ecosystem,
        )

    def run_ticks(self, ticks: int) -> None:
        if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks < 0:
            raise ValueError("ticks must be a non-negative integer")
        for _ in range(ticks):
            self.tick()

    def to_dict(self) -> dict:
        modules = dict(self.modules)
        modules["ecosystem"] = self.ecosystem.to_dict()
        modules["creatures"] = self.creatures.to_dict()
        return {
            "seed": self.seed,
            "clock": self.clock.to_dict(),
            "modules": modules,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WorldState":
        world = cls.__new__(cls)
        world.seed = data["seed"]
        world.clock = SimulationClock.from_dict(data["clock"])
        modules = dict(data.get("modules", {}))
        ecosystem_data = modules.pop("ecosystem", None)
        creatures_data = modules.pop("creatures", None)
        water_dataset = load_water_dataset(world.clock.config.resolved_world_data_path)
        geography = build_grid_geography(water_dataset, world.clock.config.cell_size_m, _world_bounds(world.clock.config))
        world.ecosystem = (
            EcosystemSystem.from_dict(
                ecosystem_data,
                seed=world.seed,
                config=world.clock.config,
                geography=geography,
            )
            if ecosystem_data is not None
            else EcosystemSystem(seed=world.seed, config=world.clock.config, geography=geography)
        )
        world.creatures = (
            CreatureSystem.from_dict(
                creatures_data,
                seed=world.seed,
                config=world.clock.config,
                geography=geography,
                water_dataset=water_dataset,
            )
            if creatures_data is not None
            else CreatureSystem(
                world.seed,
                world.clock.config,
                geography,
                water_dataset,
                ecosystem=world.ecosystem,
            )
        )
        world.modules = modules
        return world


def _world_bounds(config: SimulationConfig) -> TerrainBounds:
    return TerrainBounds(
        -config.world_width_m / 2,
        config.world_width_m / 2,
        -config.world_length_m / 2,
        config.world_length_m / 2,
    )
