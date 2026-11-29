# Genesis 3 Phase 0.5 Water and Visual Polish Design

## Intent

Turn the current dark, sparse landscape into a credible temperate valley with
healthy tree crowns, varied green meadow/forest ground, and three visible water
bodies. Preserve the deterministic Python engine, protocol v1, simulation UI,
and Phase 0.5 renderer architecture. Do not implement ecology or animal
hydration.

## Selected Approach

Use `shared/world/water-bodies.json` as the only geographic definition of
surface water. The frontend imports this engine-neutral JSON, validates it,
uses it to carve terrain, builds matching polygonal water surfaces, and excludes
vegetation from water and shore zones. A future Python ecology module will read
the same file instead of copying coordinates.

Rejected alternatives were a TypeScript-only definition, which would invite a
second Python copy, and a protocol-v1 extension, which would change the stable
contract and start Phase 1 prematurely.

## Coordinate System and Schema

Coordinates are metres in a right-handed world frame. The origin is the centre
of the 200 x 200 m terrain; `x` increases east, `y` increases upward, and `z`
increases south. Polygon vertices are absolute `[x, z]` pairs ordered
counter-clockwise when viewed from above. They do not repeat the first vertex.

The JSON contains a schema version, coordinate-system documentation, terrain
bounds, and `waterBodies`. Every body has:

- stable `id` and `type` (`lake` or `pond`);
- an irregular polygon `contour`;
- `surfaceElevationM` and `maxDepthM`;
- `shore.innerWidthM` for the submerged shelf and `shore.outerWidthM` for the
  dry bank transition.

The initial deterministic dataset contains:

| ID | Type | Approximate centre | Footprint | Surface | Maximum depth |
| --- | --- | --- | --- | --- | --- |
| `legacy-southwest-pond` | pond | (-86, -86) | 11 x 9 m | -1.35 m | 1.2 m |
| `central-valley-lake` | lake | (-48, -43) | 46 x 28 m | 0.65 m | 3.8 m |
| `northeast-meadow-pond` | pond | (79, 73) | 24 x 17 m | 0.55 m | 2.0 m |

Contours plus outer shore widths must stay inside `[-100, 100]` on both axes.

## Spatial and Terrain Rules

`WaterBodies.ts` is data-only and imports no Three.js or Python code. It exposes
validated `WATER_BODIES`, point-in-polygon, nearest-edge distance,
`waterBodyAt(x, z)`, `isAquaticAt(x, z)`, and
`distanceToNearestWater(x, z)`. Together with `heightAt(x, z)`, these are pure,
deterministic queries over the canonical data.

`Terrain.ts` retains the existing FBM as `baseHeightAt()`. Its public
`heightAt()` deterministically applies every basin:

- outside the outer bank, return the original height unchanged;
- across `outerWidthM`, ease downward toward a bank just above the water;
- at the contour, keep terrain below the water surface to prevent z-fighting;
- across `innerWidthM`, ease from a shallow submerged shelf toward
  `maxDepthM` without raising terrain that is already lower.

The same carved `heightAt()` drives mesh vertices, slope sampling, vegetation
placement, and future spatial queries. Polygonal `ShapeGeometry` surfaces use
the exact contours and elevations from the JSON; no rectangular water planes
remain.

## Validation

Canonical data validation rejects fewer than three vertices, non-finite values,
zero-area polygons, self-intersections, contour/shore coordinates outside the
terrain, invalid depths or shore widths, duplicate IDs, and intersecting bodies
whose shore zones overlap. Tests also prove deterministic terrain queries,
water membership, a submerged basin floor, progressive banks, and vegetation
exclusion using the shared spatial functions.

## Visual Corrections

### Foliage

The optimized GLBs already mark foliage `BLEND` and `DoubleSide`. Runtime code
currently adds `alphaTest = 0.25`, thinning already simplified leaf cards.
Preserve double-sided foliage and replace blended sorting with Three.js
`alphaHash` where browser validation shows correct cutouts; otherwise retain
the GLTF blend settings without an extra cutoff. Keep the fuller near/far
Jacaranda LODs and validate crown density at panorama and forest distances.

### Ground and Vegetation

Retain the PBR maps and macro relief. Shift vertex colours toward temperate
olive, meadow, damp-bank, and muted earth tones using deterministic low-frequency
variation and distance to shared water contours. Distribute grass across open
meadows and shore-adjacent dry ground, while trees remain clustered in groves
with clearings. Tree and grass exclusion use the canonical shore distances.

### Lighting

Raise hemisphere fill, environment intensity, and exposure modestly; warm the
ground contribution and keep the existing HDR sky/directional sun. Avoid
post-processing and reflection passes.

## Performance

Keep instanced rendering and bucketed LOD. Add a renderer-side triangle
breakdown for terrain, trees, grass, rocks, and water so the 3.17 M total is
actionable. Water geometry is negligible; optimise foliage only when the
breakdown and real-browser views justify it. Low/medium/high retain distinct
density, distance, pixel-ratio, and shadow budgets. Medium remains the target
profile for a foreground 1080p RTX A2000 run.

## Browser Acceptance

Validate in a real browser after asset loading. Capture a panorama, corrected
tree crowns, the main lake, the secondary pond, and one view locating all three
bodies. Confirm each body is visible from a reachable camera position, terrain
does not pierce the water, shores transition progressively, simulation controls
still work, and the application console is clean. Report the actual GPU and do
not infer RTX A2000 performance from another adapter.

## Risks and Non-goals

Polygon carving is sampled by the existing 128-segment terrain, so very narrow
shore detail is intentionally excluded. Transparent foliage can remain
fill-rate bound. No streams, wetland ecology, water resources, protocol changes,
animals, or Phase 1 systems are included.
