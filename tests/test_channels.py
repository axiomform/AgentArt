"""Read shader data from actual skinned FBX files and the static GLB snapshot."""

from collections import defaultdict
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector
import numpy as np

from agentart.export import export_fbx
from agentart.geometry import MeshBuilder
from agentart.glb import export_glb
from agentart.inspection import inspect_model
from agentart.model import Model
from agentart.profiles import rectangle
from agentart.rendering import render_preview
from agentart.rigging import Skeleton
from build import BRASS, SWATCHES
from test_glb import _unpack, check_round_trip
from test_rendering import read


PLUME = Path(__file__).resolve().parents[1] / "examples/luminous_plume.py"
LAYERS = ["UVMap", "LocalUV", "Controls"]


def read_fbx(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    assert bpy.ops.import_scene.fbx(filepath=str(path)) == {"FINISHED"}
    obj, = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert obj.parent.type == "ARMATURE" and obj.find_armature() == obj.parent
    assert obj.data.uv_layers.keys() == LAYERS
    assert obj.data.uv_layers.active.name == "UVMap"
    return obj


def check_plume_fbx(path, model, expected):
    obj = read_fbx(path)
    mesh = obj.data
    assert obj.parent.data.bones["Plume"].parent.name == "Ferrule"
    assert obj.vertex_groups.keys() == ["Ferrule", "Plume"]
    assert len(mesh.vertices) == len(expected)
    weights = np.zeros((len(mesh.vertices), 2))
    for vertex in mesh.vertices:
        for group in vertex.groups:
            weights[vertex.index, group.group] = group.weight
    heights = np.array([v.co.y for v in mesh.vertices])
    blend = np.clip((heights - .10) / .06, 0, 1)
    assert np.count_nonzero((blend > 0) & (blend < 1)) == 24
    np.testing.assert_allclose(weights, np.column_stack((1 - blend, blend)), atol=1e-6)

    maps = {}
    for name, source in model.texture_maps().items():
        image = bpy.data.images.load(str(path.with_name(f"{path.stem}{name}.png")))
        image.alpha_mode = "CHANNEL_PACKED"
        image.colorspace_settings.name = "Non-Color"
        pixels = np.empty_like(source, dtype=np.float32)
        image.pixels.foreach_get(pixels.ravel())
        maps[name] = np.rint(pixels * 255).astype(np.uint8)
        np.testing.assert_array_equal(maps[name], source)
        bpy.data.images.remove(image)

    # Triangulation can repeat a corner. Every association with a control
    # point must survive, including two different U values along the cut.
    actual = defaultdict(set)
    for loop in mesh.loops:
        actual[loop.vertex_index].add(tuple(tuple(layer.data[loop.index].uv) for layer in mesh.uv_layers))
    assert actual == expected
    atlas, local, controls = (np.array([p.uv[:] for p in layer.data]) for layer in mesh.uv_layers)
    indices = np.array([loop.vertex_index for loop in mesh.loops])
    y = heights[indices]
    lit = np.isclose(y, .058) | (y >= .08)
    h, w = model.emission.shape[:2]
    pixels = (atlas[:, 1] * h).astype(int), (atlas[:, 0] * w).astype(int)
    emission = maps["Emission"][pixels][:, :3]
    assert np.array_equal(emission.any(axis=1), lit)
    assert np.array_equal(maps["BaseColor"][pixels][lit, :3], emission[lit] // 4)
    assert not local[~lit].any() and not controls[~lit].any()
    v = (y[lit] - .058) / .224
    np.testing.assert_allclose(local[lit, 1], v, atol=1e-6)
    np.testing.assert_allclose(controls[lit, 0], v**2, atol=1e-6)
    assert np.all(controls[lit, 1] == 1)
    assert set(controls[lit, 0]) == {(i / 8)**2 for i in range(9)}
    start = set(indices[lit & (local[:, 0] == 0)])
    assert len(start) == 9 and start == set(indices[lit & (local[:, 0] == 1)])
    sides = np.ptp(y.reshape(-1, 3), axis=1) > 0
    assert np.max(np.ptp(local[:, 0].reshape(-1, 3)[sides], axis=1)) <= 1/12 + 1e-6

    # Exercise the imported skin in a second pose without saving animation.
    def evaluated_positions():
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        return np.array([v.co[:] for v in evaluated.data.vertices])

    rest = evaluated_positions()
    bone = obj.parent.pose.bones["Plume"]
    bone.rotation_mode = "XYZ"
    bone.rotation_euler.x = .2
    displacement = np.linalg.norm(evaluated_positions() - rest, axis=1)
    fixed = displacement[heights < .10].max()
    tip = displacement[np.isclose(heights, .282)].min()
    assert fixed < 1e-6 and tip > .03
    print(f"FBX has {len(start)} seam vertices, flex samples {sorted(set(controls[lit, 0]))}, "
          f"{len(np.unique(indices[~lit]))} rigid metal vertices. "
          f"Pose displacement in metres is at most {fixed:.8f} at the root and at least {tip:.6f} at the tip.")


def check_snapshot(path):
    doc, binary = _unpack(path)
    attrs = doc["meshes"][0]["primitives"][0]["attributes"]
    assert set(attrs) == {"POSITION", "NORMAL", "TEXCOORD_0", "TEXCOORD_1", "TEXCOORD_2"}

    def pairs(name):
        acc = doc["accessors"][attrs[name]]
        assert (acc["type"], acc["componentType"]) == ("VEC2", 5126)
        view = doc["bufferViews"][acc["bufferView"]]
        offset = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        return np.ndarray((acc["count"], 2), "<f4", binary, offset, (view.get("byteStride", 8), 4))

    # Raw glTF flips the second component of *every* UV set, even Controls.
    uv, controls = pairs("TEXCOORD_1"), pairs("TEXCOORD_2")
    lit = controls[:, 1] == 0
    assert set(controls[:, 1]) == {0, 1}
    assert np.all(uv[~lit] == (0, 1)) and np.all(controls[~lit] == (0, 1))
    assert set(uv[lit, 1]) == {i / 8 for i in range(9)}
    np.testing.assert_allclose(controls[lit, 0], (1 - uv[lit, 1])**2)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model = runpy.run_path(str(PLUME))["build"]()
    check_round_trip(path, model)
    model.mesh.free()


def check_plume(output):
    model = runpy.run_path(str(PLUME))["build"]()
    before = inspect_model(model)
    assert not before["errors"] and not before["warnings"]
    assert before["channels"]["order"] == LAYERS and before["channels"]["enabled"]
    report = render_preview(model, output, size=160, glb=True)
    assert report["export"]["bind_pose_snapshot"] and not report["export"]["skinned"]
    assert report["export"]["embedded_textures"] == 3
    assert before == inspect_model(model)
    front = read(output / "Front.png", 160)
    # Emit at the tip, keep the steel band dark.
    assert np.all(front[115:122, 64:70, 0] > .8) and front[29, 70, 0] < .4
    bm = model.mesh.bm
    bm.verts.index_update()
    expected = defaultdict(set)
    for face in bm.faces:
        for loop in face.loops:
            expected[loop.vert.index].add(tuple(tuple(loop[layer].uv) for layer in bm.loops.layers.uv.values()))
    path = output / "LuminousPlume.fbx"
    export_fbx(path, model)
    check_plume_fbx(path, model, expected)
    check_snapshot(output / "Model.glb")


def check_mirrors(output):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig = Skeleton()
    rig.add("Root", None, Vector((0, 0, 0)), Vector((0, 1, 0)))
    mesh = MeshBuilder(SWATCHES, rig)
    for side in mesh.mirrored():
        frame = side.local((3, 0, 0))
        frame.sweep([(0, 0, 0), (0, 2, 0), (0, 2, 2), (0, 0, 2)], rectangle(), BRASS,
                    closed=True, radius=.1, skin="Root", channels=lambda u, v: ((2*u - .5, v), (.123456, .654321)))
        a, b, c, d = frame.ring([(0, 0, 4), (1, 0, 4), (1, 1, 4), (0, 1, 4)], skin="Root")
        frame.patch([a, b, c], [(0, 0), (.2, 0), (.2, .8)],
                    channels=[((i, -i), (.2*i, .3*i)) for i in range(3)])
        frame.face([a, c, d], BRASS)
    model = Model.from_palette(mesh)
    report = inspect_model(model)
    assert not report["errors"] and report["uv"]["outside"] == 0
    assert report["channels"]["LocalUV"]["min"] == [-.5, -2]
    path = output / "Mirrored.fbx"
    export_fbx(path, model)
    data = read_fbx(path).data
    sides = [defaultdict(set), defaultdict(set)]
    for loop in data.loops:
        x, y, z = data.vertices[loop.vertex_index].co
        sides[x < 0][(abs(x), y, z)].add(tuple(tuple(layer.data[loop.index].uv) for layer in data.uv_layers))
    assert sides[0] == sides[1] and len(sides[0]) == 20
    for (_, _, z), samples in sides[0].items():
        if z == -4:
            continue
        for _, _, controls in samples:
            np.testing.assert_allclose(controls, (.123456, .654321), atol=1e-7)
    assert any({uv for _, uv, _ in samples} == {(-.5, 0), (-.5, 1), (1.5, 0), (1.5, 1)}
               for samples in sides[0].values())
    patch = sides[0][(4, 1, -4)]
    assert {uv for _, uv, _ in patch} == {(2, -2), (0, 0)}
    for atlas, uv, controls in patch:
        if uv == (2, -2):
            np.testing.assert_allclose([atlas, controls], [(.2, .8), (.4, .6)])
        else:
            assert controls == (0, 0)
    print("Verified mirrored skinned FBX data, both closed sweep seams and custom atlas patches.")


def check_invalid():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mesh = MeshBuilder(SWATCHES)
    mesh.stack([(0, 1), (1, .5)], surface=BRASS, channels=lambda u, v: ((u, v), (v, 1)))
    model = Model.from_palette(mesh)
    layers = mesh.bm.loops.layers.uv
    layers.remove(layers["Controls"])
    with TemporaryDirectory() as temp:
        for export, name in ((export_fbx, "Invalid.fbx"), (export_glb, "Invalid.glb")):
            with np.testing.assert_raises_regex(ValueError, "Controls"):
                export(Path(temp) / name, model)
        assert not list(Path(temp).iterdir())
    mesh.free()


if __name__ == "__main__":
    directory = Path(sys.argv[1]).resolve()
    check_plume(directory)
    check_mirrors(directory)
    check_invalid()
