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

## Export a model

Pass the destination FBX path in an existing directory and the model to
[export_fbx](src/agentart/export.py). It returns the FBX and sibling PNG
paths. Each export needs an empty scene and consumes the construction
mesh. Call `mesh.free()` when discarding a mesh without exporting.
