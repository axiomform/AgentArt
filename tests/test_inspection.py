"""Exercise the report and its failure cases in the pinned Blender runtime."""

from hashlib import sha256
import json

from agentart.geometry import MeshBuilder
from agentart.inspection import inspect_model
from agentart.materials import palette
from agentart.model import Model
from build import SWATCHES, arm, hinge, post, pulley


def check(model):
    report = inspect_model(model)
    json.dumps(report, allow_nan=False)
    return report


for build, bones in ((post, 0), (hinge, 2), (arm, 23), (pulley, 1)):
    model = build()
    mesh = model.mesh.bm
    positions = [tuple(v.co) for v in mesh.verts]
    faces = len(mesh.faces)
    report = check(model)
    assert not report["errors"] and not report["warnings"], report
    assert report["channels"] == {"enabled": False, "order": ["UVMap"]}
    assert report["rigging"]["bones"] == bones
    assert report["geometry"]["faces"] == faces
    # The pulley has seven capped solids and one annular rim (Euler characteristic zero).
    solids = 7 if build is pulley else 1
    assert report["geometry"]["triangles"] == 2 * len(positions) - 4 * solids
    assert positions == [tuple(v.co) for v in mesh.verts] and faces == len(mesh.faces)
    if build is post:
        assert report["dimensions"]["height"] == 1 and report["rigging"]["mounts"]["Top"][1][3] == 1
    if build is hinge:
        assert report["rigging"]["sockets"]["Tip"]["parent"] == "Arm"
        first, second, *_ = mesh.verts
        first[model.mesh.deform].clear()
        second[model.mesh.deform][0] = 0.3
        invalid = check(model)
        assert invalid["errors"] and invalid["rigging"]["unweighted_vertices"] == 1
        assert invalid["rigging"]["invalid_weights"] == 1
    model.mesh.free()

builder = MeshBuilder(SWATCHES)
model = Model(builder, *palette(SWATCHES, 16, 16))
assert check(model)["errors"]
points = builder.ring([(0, 0, 0), (1, 0, 0), (0, 1, 0)])
builder.patch(points, [(0, 0), (2, 0), (0, 1)])
report = check(model)
assert report["warnings"] and not report["errors"]
assert report["uv"]["outside"] == 1 and report["geometry"]["boundary_edges"] == 3
model.emission = model.base_color.copy()
model.variants["Reverse"] = model.base_color[::-1]
textures = check(model)["materials"]["textures"]
for name, pixels in model.texture_maps().items():
    assert textures[name] == dict(width=16, height=16, sha256=sha256(pixels.tobytes()).hexdigest())
model.emission[0, 0, 0] ^= 1
model.metallic_smoothness[0, 0, 3] ^= 1
updated = check(model)["materials"]["textures"]
assert {k for k in textures if textures[k] != updated[k]} == {"Emission", "MetallicSmoothness"}
points[2].co = (2, 0, 0)
assert check(model)["geometry"]["degenerate_triangles"] == 1
builder.bm.loops.layers.uv.remove(builder.uv)
assert not check(model)["uv"]["present"]
points[0].co.x = float("nan")
model.base_color = model.base_color[:, :, :3]
assert len(check(model)["errors"]) == 3
builder.free()

builder = MeshBuilder(SWATCHES)
builder.stack([(0, 2), (1, 1)], surface=SWATCHES[0], channels=lambda u, v: ((u * 4 - 2, -v), (v, .5)))
model = Model.from_palette(builder)
report = check(model)
assert not report["errors"] and not report["warnings"] and report["uv"]["outside"] == 0
assert report["channels"]["LocalUV"] == dict(corners=36, invalid=0, min=[-2, -1], max=[2, 0])
layers = builder.bm.loops.layers.uv
face, *_ = builder.bm.faces
loop, *_ = face.loops
loop[layers["LocalUV"]].uv.x = float("inf")
loop[layers["Controls"]].uv.y = 1.01
invalid = check(model)
assert len(invalid["errors"]) == 2 and invalid["uv"]["non_finite"] == 0
assert invalid["channels"]["LocalUV"]["invalid"] == invalid["channels"]["Controls"]["invalid"] == 1
layers.remove(layers["LocalUV"])
assert any("LocalUV" in error for error in check(model)["errors"])
layers.new("LocalUV")
assert any("order" in error for error in check(model)["errors"])
layers.remove(layers["LocalUV"])
layers.remove(layers["Controls"])
assert check(model)["errors"]
builder.free()
print("Verified inspection, open surfaces and invalid geometry, textures and skinning.")
