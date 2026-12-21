# Shape and attachments

Use the selected checkout's `API.md` to check which constructors are present.
Older project pins may only have `ellipse`, `section`, `loft` and `sleeve`.
Model axes are +X right, +Y up and +Z forward. The front camera looks from
+Z, so +X appears on the image's left. Choose an origin such as a grip or
floor. Design the silhouette and negative spaces before trim.

```python
from agentart.geometry import MeshBuilder
from agentart.materials import Surface
from agentart.model import Model

def build():
    brass = Surface((205, 139, 59), 0.75, 0.43)
    ink = Surface((20, 45, 73), 0.12, 0.38)
    mesh = MeshBuilder((brass, ink))
    mm = mesh.local(unit="mm")
    mm.stack([(0, 110), (30, 140), (190, 100), (210, 110)], [brass, ink, brass])
    for side in mm.radial(6, phase=.5):
        side.beam((0, 30, 140), (0, 190, 100), 10, 12, brass)
    mm.mount("Top", position=(0, 210, 0))
    return Model.from_palette(mesh, size=(32, 64))
```

## Place a part once and reuse it

Create a child with `part = mesh.local(origin=(0, .3, 0), yaw=angle, unit="cm")`.
An origin uses parent units. The root uses metres. Children inherit m, cm or mm.
Yaw turns +Z toward +X in radians. Use `oriented(normal, reference, origin=...)`
to align +Z to a normal and +X to a projected reference. Avoid parallel vectors.

Pass local points directly to the frame's drawing methods. `part.point(p)`
already gives model metres. `part.direction(v)` skips translation and unit
conversion. Every frame writes into the same mesh. Use `radial(n, phase=.5)`
for half-step offsets around Y, `linear(n, xyz_step)` for rows and
`mirrored("X")` for the original side and its reflection. Draw one side of a
symmetric part in each frame. Build shared center pieces once outside the loop.

## Choose the construction

- For blockout use `box(center, size, surface)` and `ellipsoid(center, radii, surface)`.
  A box takes full dimensions. A `beam(start, end, width, depth, surface)`
  follows a segment. Set `reference=` to control the width direction.
- Use `cylinder(start, end, radius, surface)` or `cone(..., top_radius=0)`.
  Use `sleeve(start, end, [(0, r1), (.6, r2), (1, r3)], [a, b])` for bands.
  Band positions are fractions. For a sharp tip use a cone or a single apex.
- For varied sections use `loft_profile(profile, [(center, (rx, rz)), ...], surface=s)`.
  The profile lives in XZ. Use `agentart.profiles.regular_polygon(n)` for unit
  circumradius or `agentart.geometry.ellipse(n)` for independently normalized
  axes. Phase .5 faces a facet along +Z, phase 0 a ridge. Use `stack` for
  (height, circumradius) rows including ledges and return walls.
- Use `extrude(profile, depth, surface)` for planar designs centered on local
  XY, extending half the depth each way along Z. Use `rectangle`,
  `chamfered_rectangle`, `star` from `agentart.profiles` or a simple outline
  without holes, crossings or a repeated closing point.
- For a ring in XY use `torus(center, radius, tube_radius, surface)`. Use
  `revolve([(r, y), ...], surface)` for a closed profile around Y with all
  radii positive. For a bent tube use `sweep(path, profile, surface, radius=r)`.
  Avoid tight turns where the tube folds through itself.
- For custom sections use `loft(rows, surface=s)` or one swatch per interval
  via `surfaces=[...]`. Open the ends with `caps=False` or join last to first
  with `closed=True`. Omit the repeated end ring. For hand-built topology use
  `ring`, `bridge`, `fan(ring, tip, surface=s)`, `face` and `patch` with explicit UVs.
- Use unique mount names with `mount(name, position=xyz)` or a local 4×4 pose.
  GLB conversion handles axis changes. Build skeletons first. Give each vertex
  up to four positive weights summing to one. Callbacks receive model metres.
  Name the intended bone on each mirrored side. GLB saves the static bind
  pose and mesh mounts.

Use `examples/watchtower.py` for repeated walls and stairs,
`examples/clockwork_beetle.py` for mirrored assemblies and
`examples/arcane_lantern.py` for layered profiles and custom facets.
