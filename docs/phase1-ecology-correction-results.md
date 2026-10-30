# Phase 1 Ecology Correction Results

## Vegetation equations

Before, light was part of `condition = min(temperature, moisture, light, fertility)`. Growth used that condition and loss used `(1 - condition)^2`, so normal darkness simultaneously allowed weak growth, marked every terrestrial cell stressed, and caused large nightly losses.

After the correction:

- `environment = min(temperature, moisture, fertility)`
- `photosynthesis = growth_rate × environment × solar_light × biomass × (1 - biomass / capacity)`
- `respiration = 0.00005 × biomass` per simulated hour
- `stress_loss = 0.002 × (1 - environment)^2 × biomass` per simulated hour

No coefficient changed. Repeated unfavorable hourly updates provide exposure duration without adding serialized state.

## Multi-seed headless validation

Daily values were sampled for 90 days. All sampled values were finite and bounded.

| Seed | Initial biomass | Day 30 biomass | Day 90 biomass | Day 30 moisture | Day 90 moisture | Stress range |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 49,268 kg | 52,113 kg | 57,094 kg | 76.4% | 77.8% | 2.26% |
| 7 | 49,694 kg | 52,587 kg | 57,206 kg | 74.8% | 76.5% | 2.52–2.58% |
| 42 | 49,176 kg | 52,163 kg | 57,251 kg | 78.0% | 75.1% | 2.58% |

| Seed | Growth 0–30 d | Loss 0–30 d | Growth 0–90 d | Loss 0–90 d |
|---:|---:|---:|---:|---:|
| 1 | 15,271 kg | 12,425 kg | 45,119 kg | 37,293 kg |
| 7 | 15,201 kg | 12,308 kg | 45,044 kg | 37,532 kg |
| 42 | 15,230 kg | 12,243 kg | 45,088 kg | 37,013 kg |

Seed 42 daily checkpoints:

| Day | Biomass | Mean soil moisture | Stressed cells |
|---:|---:|---:|---:|
| 1 | 49,072 kg | 46.2% | 2.58% |
| 7 | 49,820 kg | 67.5% | 2.58% |
| 14 | 50,538 kg | 79.1% | 2.58% |
| 30 | 52,163 kg | 78.0% | 2.58% |
| 60 | 54,730 kg | 75.6% | 2.58% |
| 90 | 57,251 kg | 75.1% | 2.58% |

The remaining stressed cells are fertility-limited. Generated weather did not reach the tested extreme-temperature threshold during these runs; focused tests cover that path.

## Soil-moisture sensitivity

No hydrology coefficient was changed.

| 30-day scenario | Final mean | Inland | Shore | Infiltration | Shore recharge | Evapotranspiration | Drainage |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dry, no rain | 10.0% | 6.4% | 76.3% | 0.000 | 0.147 | 0.287 | 0.126 |
| Continuous 2 mm/h rain | 78.2% | 78.0% | 81.8% | 1.978 | 0.129 | 0.074 | 1.604 |
| Dynamic weather, seed 42 | 78.0% | 77.9% | 81.5% | 1.663 | 0.133 | 0.152 | 1.217 |

Flux columns are integrated changes in normalized mean soil moisture. The 75–80% equilibrium is caused by precipitation infiltration being balanced mainly by drainage above 75%; evapotranspiration is secondary. Dry inland cells do dry strongly, while shoreline recharge remains intentionally persistent. The generated climate is therefore wet but directionally coherent; climate calibration remains separate from the nocturnal-stress defect.

## Sky A/B and verification

The A-side capture showed the diagonal boundary with only 7% cloud cover. The old layer was a 140 m square whose minimum opacity remained 0.08 even at zero cloud cover. The corrected layer is a 300 m circle with a radial UV fade; opacity is `0.42 × cloud_cover` and the mesh is hidden at zero.

- Before: [night-stable-medium.png](screenshots/phase1/night-stable-medium.png)
- After, night/rain at 93% clouds: [night-clouds-after.png](screenshots/phase1/night-clouds-after.png)
- After, daylight/rain at 49% clouds: [day-clouds-after.png](screenshots/phase1/day-clouds-after.png)

No finite diagonal boundary is visible in either corrected capture. The circle adds only 62 triangles relative to the old two-triangle plane and does not add a material or draw call.

## Final verification

- Backend: **131 passed**, with two dependency deprecation warnings from pytest-asyncio/AnyIO and Starlette/httpx.
- Frontend: **71 passed** across 16 files.
- Production build: passed; JavaScript **776.09 kB**, **211.01 kB gzip**.
- Pure 90-day seed-42 headless run: **6.941 s**.
- Seeds 1, 7, and 42: 30/90-day rerun reproduced the table, all arrays finite, exact save/restore continuation true.
- Browser, Medium/Intel diagnostic: corrected day and night captures both reported 87 draw calls and 4,851,942 scene triangles in the sampled camera state.
- Protocol directories and canonical shared geography have no diff in this correction series.

The browser remains GPU-limited on Intel and these FPS samples do not replace RTX A2000 calibration.

## Remaining limitations

- The generated climate remains wet: drainage stabilizes mean moisture near 75–80%. This is a later climate-calibration topic, not a reason to retune the corrected plant equations.
- Stress exposure is represented by repeated deterministic hourly losses rather than a separate serialized damage-memory variable.
- Clouds remain a lightweight two-dimensional procedural layer, not volumetric clouds.

## Final review

The targeted diff was reviewed against the approved plan from `1d8a1c8` through `1d54790`. No critical or important issue was found. One minor test limitation remains: the shader-edge unit test inspects the radial-fade source, while the real-browser day/night captures provide the rendered A/B evidence.
