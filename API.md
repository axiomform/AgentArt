# AgentArt API

Run a Python entry point with the [Blender launcher](DEVELOPMENT.md).
It adds the engine source and the entry point's directory to the import
path, passes the script arguments through `sys.argv` and starts with an
empty scene. The [test recipes](tests/build.py) build and export a static
post, a joint with a custom rig and an arm on a humanoid skeleton.

## Build a mesh

Work in metres with +X right, +Y up and +Z forward. Pass the same ordered
swatches to [MeshBuilder](src/agentart/geometry.py) and
[palette](src/agentart/materials.py).

- Use `ellipse` and `section` for profiles in XZ. `loft` connects successive
  sections, with one surface per interval. `sleeve` orients a round profile
  along a segment.
- Use `vertex` and `ring` for shared vertices. Join equal rings with
  `bridge`, cap paired walls with `close_edges` or supply the rings to
  `solid`. Use `face` for a swatch and `patch` for explicit UVs.
- Place a named attachment with `mesh.mount(name, matrix)` in mesh space.

## Rig a model

Build a [Skeleton](src/agentart/rigging.py) in parent-first order before
creating the mesh. Bone heads and tails are in model space. The forward
vector fixes the bone roll. Use `socket` for a transform relative to the
bone head. [HumanoidSkeleton](src/agentart/humanoid.py) builds a symmetric
T-pose from explicit dimensions. Left uses −X and the suffix `.L`.

Supply skin weights for every vertex of a rigged mesh. Use a bone name, a
mapping of up to four positive weights summing to one, or a function of
the vertex position returning that mapping. `limb` joins two bones with a
blended ring at the joint.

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
