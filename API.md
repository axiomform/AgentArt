# AgentArt API

Run a Python entry point with the [Blender launcher](DEVELOPMENT.md).
It adds the engine source and the entry point's directory to the import
path, passes the script arguments through `sys.argv` and starts with an
empty scene. The [test recipes](tests/build.py) build and export a static
post, a joint with a custom rig, an arm on a humanoid skeleton and a pulley.

## Build a mesh

[MeshBuilder](src/agentart/geometry.py) writes a single mesh in metres,
with +X right, +Y up and +Z forward. Its methods also work on local frames.
Every frame shares the root's swatches, skeleton and mount names.

```python
from agentart.geometry import MeshBuilder
from agentart.materials import Surface
from agentart.model import Model
from agentart.profiles import regular_polygon

def build():
    brass = Surface((196, 127, 52), .68, .44)
    glass = Surface((50, 182, 255), .05, .6)
    mesh = MeshBuilder((brass, glass))
    mm = mesh.local(unit="mm")
    mm.stack([(0, 45), (8, 45), (12, 36), (60, 28)], [brass, brass, glass])
    for side in mm.radial(6, phase=.5):
        side.beam((0, 8, 37), (0, 60, 28), 5, 5, brass)
    mm.sweep([(-26, 60, 0), (-20, 83, 0), (0, 93, 0), (20, 83, 0), (26, 60, 0)],
             regular_polygon(8), brass, radius=3)
    mm.mount("Grip", position=(0, 93, 0))
    return Model.from_palette(mesh, emissive=(glass,), diffuse_scale=.25)
```

### Frames and repetition

- `local(origin=(0, 0, 0), yaw=0, unit=None)` places the child origin in
  **parent units**. Yaw is in radians about local Y, turning +Z toward +X.
  Choose `"m"`, `"cm"` or `"mm"`. Children inherit the parent's unit by default.
- `oriented(normal, reference, origin=(0, 0, 0))` aligns +Z with the normal
  and +X with the projection of the reference onto the perpendicular plane.
  Supply two nonzero, nonparallel directions in the parent frame.
- `point(xyz)` returns a model-space position in metres. `direction(xyz)`
  applies the basis alone, preserving length. Pass **local** coordinates to
  frame methods. Use a converted point only with the root builder.
- `radial(count, phase=0)` yields frames around Y. Phase is a fraction of
  one interval, so `.5` offsets the array by half a step. `linear(count, step)`
  starts at the current origin and adds the local XYZ step for each copy.
- `mirrored(axis="X")` returns the original frame and its reflection through
  the plane perpendicular to X, Y or Z. Draw with the returned frame to keep
  face winding and UVs paired. Mirroring leaves bone names unchanged.
- `mount(name, pose)` takes a local 4×4 pose. `mount(name, position=xyz)`
  uses the frame orientation. Only the translation changes units. A mirrored
  mount keeps reflected up and forward and reconstructs its right axis.
  A name must be unique across the whole mesh.

### Profiles and topology

[Profiles](src/agentart/profiles.py) are sequences of 2D points. Import
these functions from `agentart.profiles`. The original `agentart.geometry`
imports of `ellipse` and `section` remain available. Omit the
closing point. `polygon(points)` checks a simple loop in either winding.
Raw point lists work directly with the profile methods.

| Profile | Dimensions |
| --- | --- |
| `regular_polygon(sides, phase=.5)` | Unit circumradius. Phase 0 puts a vertex on the positive second axis, .5 centers a facet there. |
| `ellipse(sides, phase=.5)` | Legacy independent normalization of each axis. A default hexagon spans 2 × 2, while a regular one spans 2 × √3. |
| `rectangle(width=2, height=2)` | Full extents about the origin. |
| `chamfered_rectangle(width=2, height=2, chamfer=.25)` | Trim this distance along each adjoining edge. Keep it below half the shorter side. |
| `star(points, outer_radius=1, inner_radius=.5, phase=0)` | Alternating radii, phase in steps between outer tips. |

`section(center, radii, profile)` maps the outline into XZ.
`loft_profile(profile, sections, ...)` takes a sequence of
`((x, y, z), (rx, rz))` pairs. The two positive factors scale the outline.
`stack(levels, ..., sides=6, phase=.5)` uses a regular polygon with
`(height, circumradius)` pairs. Repeating a height with a new radius makes
a shelf. Reverse height order partway through for a return wall.

`loft(sections, ...)` takes equal-length rings of XYZ coordinates. The three
loft methods accept `surface=brass` or a positional list of interval swatches
(`surfaces=...`). A capped loft reuses the first and last interval colors at
its ends. Use `caps=False` for open ends. With raw `loft(..., closed=True)`,
specify at least three rings and one color per ring. The final color bridges
the last ring to the first, sharing their vertices. Omit repeated end rings
and caps. `sleeve(start, end, bands, surfaces, sides=8)` places circular rings
along a segment using `(fraction, radius)` bands. It also accepts a single
`surface=` for all intervals.

For direct topology, `vertex` and `ring` return live construction vertices.
Join matching rings with `bridge`, cap paired walls with `close_edges` or
supply the rings to `solid`. Use `face` for one swatch and `patch` for one UV
per corner. `fan(ring, tip, surface=...)` joins existing vertices to a
single apex. With `surfaces=[...]`, color i spans vertices i−1, i and the tip.

### Solids and paths

Each constructor below writes into the current frame and accepts `skin=`.
All length parameters use local units. Sizes, radii and depth are positive
except for the zero top radius of a pointed cone.

| Constructor | Geometry |
| --- | --- |
| `box(center, size, surface)` | Full XYZ dimensions. |
| `cylinder(start, end, radius, surface, sides=8)` | Polygonal shaft of constant circumradius. |
| `cone(start, end, radius, surface, top_radius=0, sides=8)` | Single apex at end, or a frustum for a positive top radius. |
| `ellipsoid(center, radii, surface, segments=12, rings=8)` | XYZ radii, meridians around Y, latitude intervals between two single poles. |
| `extrude(profile, depth, surface)` | Simple convex or concave XY polygon without holes, centered along Z. |
| `beam(start, end, width, depth, surface, reference=None)` | Rectangular member. Project the reference to orient the width. Defaults to X, switching to Z near X alignment. |
| `revolve(profile, surface, segments=32, phase=0)` | Rotate a closed (positive radius, height) outline around Y from +Z. Use `stack` for a solid with end caps on the axis. |
| `torus(center, radius, tube_radius, surface, segments=32, sides=8)` | Circular tube in XY about Z. First section at +Y. Tube radius must be smaller than the major radius. |
| `sweep(path, profile, surface, radius=1, reference=None, closed=False, caps=None)` | Scale an XY outline by radius and transport it along a 3D polyline. |

A sweep projects the reference onto the first section to set its X axis,
then carries that axis along the path with minimal rotation. Interior tangents
bisect adjacent segment directions. Closed loops spread residual twist by
distance along the loop. Omit the repeated endpoint and avoid coincident points
and exact U-turns. Keep sections small enough to clear tight bends and nearby
segments. The sweep does not resolve self-intersections.

### Optional shader channels

Use `channels=` on just the parts that need extra data. The first use adds
two UV sets to the whole mesh. Every other face, drawn before or after,
gets `((0, 0), (0, 0))`. Omit `channels` everywhere to export only `UVMap`.
Swatches, painted UVs, emission and skin weights work as usual.

```python
from agentart.geometry import MeshBuilder
from agentart.materials import Surface
from agentart.model import Model

def build():
    brass = Surface((196, 127, 52), .68, .44)
    light = Surface((255, 155, 32), .02, .55)
    mesh = MeshBuilder((brass, light))
    mesh.stack([(0, .05), (.05, .05)], surface=brass)
    mesh.stack([(.045, .04), (.15, .025), (.25, .001)], surface=light,
               channels=lambda u, v: ((u, v), (v * v, 1)))
    return Model.from_palette(mesh, emissive=(light,), diffuse_scale=.25)
```

The callback returns `((s, t), (x, y))`. Both pairs are linear float32
data per **face corner**. Using UV sets keeps the values out of color
conversion and material tinting. The engine assigns no meaning to x or y.

| Slot | FBX layer | GLB attribute | Recipe values |
| --- | --- | --- | --- |
| 0 | `UVMap` | `TEXCOORD_0` | Existing atlas UVs for all textures |
| 1 | `LocalUV` | `TEXCOORD_1` | `(s, t)`, finite within float32 range, including negative and tiled coordinates |
| 2 | `Controls` | `TEXCOORD_2` | `(x, y)`, two independent values in [0, 1] |

`loft`, `loft_profile`, `stack`, `sweep`, `bridge` and `solid` call the
function with normalized **indices**. For N points per ring, `u = i / N`.
For M rings, `v = j / (M - 1)`, or `j / M` on a closed path. A bridge has
two rings. These parameters follow input order even on unevenly spaced
sections. Remap them in the callback for other spacing.

The first point on each ring is sampled at both U=0 and U=1. Closed paths
also sample the first ring at V=0 and V=1. These cuts share construction
vertices and skin weights. Match control values across a cut when continuity
matters. Caps reuse their rim samples with U=0 at the first point. They
have no separate planar unwrap. Mirroring reverses winding while keeping
all three pairs attached to the same corners.

For a custom face, pass one entry per vertex in drawing order to
`face(points, surface, channels=...)` or `patch(points, uvs, channels=...)`.
Different faces may give a shared vertex different values. Render vertices
can split at those boundaries.

```python
mesh.face([a, b, c], light, channels=[((0, 0), (0, 1)), ((1, 0), (0, 1)), ((.5, 1), (1, 1))])
```

The [luminous plume](examples/luminous_plume.py) uses X for flex and Y for
a region mask. At the middle ring, V is .5, flex is .25 and the tip bone
weight is 1. The shader receives interpolated samples between rings. The
preview shows the textured bind pose without applying displacement.

### Palette shading

`Model.from_palette(mesh, size=(64, 256), emissive=(), diffuse_scale=0)`
packs distinct swatches as bottom-up RGBA8 stripes. Size is (width, height).
Allow several rows per stripe for texture filtering. Selected swatches emit
their original RGB. Their base RGB bytes are multiplied by `diffuse_scale`
in [0, 1] and truncated. Other swatches and the metallic/smoothness map
are unchanged. Without emitting swatches there is no emission texture.
For painted atlases and variants, use [palette](src/agentart/materials.py)
and [Model](src/agentart/model.py) directly.

## Rig a model

Build a [Skeleton](src/agentart/rigging.py) in parent-first order before
creating the mesh. Bone heads and tails are in model space. The forward
vector fixes the bone roll. Use `socket` for a transform relative to the
bone head. [HumanoidSkeleton](src/agentart/humanoid.py) builds a symmetric
T-pose from explicit dimensions. Left uses −X and the suffix `.L`.

Supply skin weights for every vertex of a rigged mesh. Use a bone name, a
mapping of up to four positive weights summing to one, or a function returning
that mapping. Its input is the final model-space position in metres, including
any reflection. `limb` joins two bones with a blended ring at the joint.

## Inspect a model

Return a [Model](src/agentart/model.py) with bottom-up RGBA8 arrays.
Base color and emission use sRGB. The linear packed map stores metallic
in red and smoothness in alpha. The palette reserves the right quarter
for swatches. Use `PANEL_WIDTH` and `PANEL_CENTER` for custom artwork.
Variant keys are extra texture suffixes appended to the model name.

Pass the model to [inspect_model](src/agentart/inspection.py) for a
JSON-compatible dictionary. Bounds and dimensions use recipe metres.
Vertex, edge and face counts describe the original mesh. Triangle counts
and zero-area checks use a copy with the preview axes and rebuilt normals.
Non-manifold counts include boundary edges. Open surfaces and UVs outside
the atlas are warnings. Check `report["errors"]` before using the model.
Mount matrices use mesh space and socket matrices are relative to bone
heads. Inspection leaves the construction mesh available for export.

`channels` reports `enabled` and UV layer `order`. When enabled, `LocalUV`
and `Controls` each report corner counts, invalid counts and component
minima and maxima. Missing or misplaced layers, non-finite values and
out-of-range controls are errors. Only `uv` checks atlas bounds on `UVMap`.

Each entry in `materials.textures` includes `width`, `height` and `sha256`.
The digest covers the source RGBA8 bytes in bottom-up row order, including
all four channels, before conversion for rendering or GLB export. Named
variants have their own entries. `BaseColor` describes the default atlas
in the inspection report even when the export selects another variant.

## Preview a model

[render_preview](src/agentart/rendering.py) inspects the model and renders
its bind pose in a temporary Blender scene. It returns the dictionary
written to `Report.json`. If inspection finds errors it writes the report
and raises `ValueError` before rendering. Check the report for warnings
such as geometry outside a locked frame.

```python
from pathlib import Path
from agentart.rendering import render_preview

output = Path("Build/Preview")
model = build()
try:
    report = render_preview(model, output, size=512)
    render_preview(model, output / "Clay", clay=True, frame_from=output / "Report.json")
finally:
    model.mesh.free()
```

The default `standard` layout shows the front from +Z, a three-quarter
view, the side from +X and the back. Use `layout="overview"` for a plan
with +Z up and three elevated views. Each view fits the projected mesh.
`frame_from` reuses all four targets, scales and light placements from
the same layout. Each transparent PNG is `size` pixels square (128–2048).
The labelled sheet `Preview.png` is twice that size on each axis.

Pass a variant key as `variant` to use that atlas for base color, or
`clay=True` to inspect shape under a matte material. The studio lights,
emission strength and color management belong to the preview scene.
Use the host project to check its final shading and animation.

## Export a GLB

[export_glb](src/agentart/glb.py) writes one self-contained file and returns
its inspection and export report. It leaves the recipe mesh available.
Use `glb=True` with `render_preview` to build the views, `Model.glb` and
`Report.json` from the same inspected triangles.

```python
from pathlib import Path
from agentart.glb import export_glb
from agentart.rendering import render_preview

model = build()
try:
    report = export_glb(Path("Build/Asset.glb"), model)
    print(report["export"]["vertices"])
    render_preview(model, Path("Build/Review"), glb=True)
finally:
    model.mesh.free()
```

Both paths accept a `variant` key for a single colorway. Clay affects
the images only. The GLB embeds sRGB base color, optional sRGB emission
and a linear texture with roughness in green and metallic in blue. Mesh
mounts become named child nodes. The Y-up conversion reflects recipe Z.
Studio lights and cameras stay out of the file.

Rigged models produce static bind-pose snapshots. Source bones and sockets
remain in the report. The GLB omits the skeleton, weights and bone sockets.
See `warnings` and `export.bind_pose_snapshot`.

The snapshot retains [shader channels](#optional-shader-channels) as
float32 `VEC2` accessors. Read by slot. Raw glTF stores **every** pair
as `(a, 1 - b)`, including the second control. Thus an unused pair is
`(0, 1)` in the file. Undo this once if reading raw data. Blender's importer
already reverses it and may rename the sets. Allow float32 rounding in
the subtraction, especially for small values of b.

The version 2 output report lists relative filenames under `artifacts`.
Only use entries from the successful run. `export` records the GLB byte
size, embedded image count, selected variant, triangle count and render
vertex count after splitting at UV seams and hard edges. `geometry`
continues to describe the source mesh.

## Export an FBX

Pass the destination FBX path in an existing directory and the model to
[export_fbx](src/agentart/export.py). It returns the FBX and sibling PNG
paths. Each export needs an empty scene and consumes the construction
mesh. Call `mesh.free()` when discarding a mesh without exporting.

FBX keeps the [three slots](#optional-shader-channels) in order when
enabled, with recipe values unchanged. Its indexed polygon-corner UVs
store doubles sourced from float32. Preserve UV seams when building
render vertices. Read slots 1 and 2 as linear pairs in the shader.
Keep the importer from regenerating lightmap UVs over them, stripping
unused sets or merging corners by position alone. Check any importer
compression against the precision your controls need.
