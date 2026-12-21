"""Inspect the actual embedded maps and round-trip the exported triangle corners."""

import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix
import numpy as np

from agentart.export import export_fbx
from agentart.geometry import BLENDER_AXES
from agentart.glb import export_glb
from agentart.inspection import inspect_model, inspected_mesh
from build import arm
from test_rendering import build


def _unpack(path):
    data = path.read_bytes()
    magic, version, length, size, kind = struct.unpack_from("<4sIII4s", data)
    assert (magic, version, length, kind) == (b"glTF", 2, len(data), b"JSON")
    document = json.loads(data[20:20+size])
    count, kind = struct.unpack_from("<I4s", data, 20+size)
    binary = data[28+size:]
    assert kind == b"BIN\0" and count == len(binary)
    assert len(document["buffers"]) == 1 and "uri" not in document["buffers"][0]
    assert len(document["scenes"]) == 1 and len(document["meshes"]) == 1
    assert not {"skins", "animations", "cameras"}.intersection(document)
    return document, binary


def _check_textures(path, model, variant):
    doc, binary = _unpack(path)
    material, = doc["materials"]
    pbr = material["pbrMetallicRoughness"]

    def pixels(binding):
        assert binding.get("texCoord", 0) == 0
        texture = doc["textures"][binding["index"]]
        image = doc["images"][texture["source"]]
        assert image["mimeType"] == "image/png" and "uri" not in image
        view = doc["bufferViews"][image["bufferView"]]
        offset = view.get("byteOffset", 0)
        png = binary[offset:offset+view["byteLength"]]
        assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[24] == 8
        with TemporaryDirectory() as temp:
            file = Path(temp) / "texture.png"
            file.write_bytes(png)
            data = bpy.data.images.load(str(file))
            try:
                result = np.empty((data.size[1], data.size[0], 4), np.float32)
                data.pixels.foreach_get(result.ravel())
                return np.rint(result * 255).astype(np.uint8)
            finally:
                bpy.data.images.remove(data)

    color = model.variants[variant] if variant else model.base_color
    assert np.array_equal(pixels(pbr["baseColorTexture"])[:, :, :3], color[:, :, :3])
    mr = pixels(pbr["metallicRoughnessTexture"])
    assert np.array_equal(mr[:, :, 2], model.metallic_smoothness[:, :, 0])
    assert np.array_equal(mr[:, :, 1], 255 - model.metallic_smoothness[:, :, 3])
    if model.emission is not None:
        assert np.array_equal(pixels(material["emissiveTexture"])[:, :, :3], model.emission[:, :, :3])
        assert material["emissiveFactor"] == [1, 1, 1]
        assert material["extensions"]["KHR_materials_emissive_strength"]["emissiveStrength"] == 1.5
    else:
        assert "emissiveTexture" not in material


def _corners(data):
    positions = np.empty((len(data.vertices), 3), np.float32)
    data.vertices.foreach_get("co", positions.ravel())
    indices = np.empty(len(data.loops), np.int32)
    data.loops.foreach_get("vertex_index", indices)
    uv = np.empty((len(data.uv_layers), len(indices), 2), np.float32)
    for layer, pairs in zip(data.uv_layers, uv, strict=True):
        layer.data.foreach_get("uv", pairs.ravel())
    normals = np.empty((len(indices), 3), np.float32)
    data.corner_normals.foreach_get("vector", normals.ravel())
    return positions[indices], uv, normals


def check_round_trip(path, model, variant=None):
    """Run in a clean test scene. Compare corner attributes across vertex splits."""
    _check_textures(path, model, variant)
    with inspected_mesh(model) as (_, mesh):
        source = bpy.data.meshes.new("Source")
        mesh.to_mesh(source)
        positions, uv, normals = _corners(source)
        bpy.data.meshes.remove(source)

    assert bpy.ops.import_scene.gltf(filepath=str(path)) == {"FINISHED"}
    objects = bpy.context.scene.objects
    obj, = [o for o in objects if o.type == "MESH"]
    assert np.allclose(obj.matrix_world, np.eye(4))
    assert len(objects) == 1 + len(model.mesh.mounts)
    for name, pose in model.mesh.mounts.items():
        assert objects[name].parent == obj
        assert np.allclose(objects[name].matrix_world, BLENDER_AXES @ pose @ BLENDER_AXES, atol=1e-5)
    actual, coords, directions = _corners(obj.data)
    assert np.allclose(actual, positions, atol=1e-6)
    assert coords.shape == uv.shape and np.allclose(coords, uv, atol=1e-6)
    assert np.allclose(directions, normals, atol=1e-4)


def check(output):
    output.mkdir(parents=True, exist_ok=True)
    original = bpy.context.scene
    other = bpy.data.objects.new("Outside", None)
    original.collection.objects.link(other)
    model = build()
    model.mesh.mount("Pivot", Matrix.Translation((0.3, 0.8, -0.2)) @ Matrix.Rotation(0.7, 4, "Y"))
    model.variants["Blue"] = model.base_color[:, :, [2, 1, 0, 3]].copy()
    before = inspect_model(model)
    path = output / "Patch.glb"
    report = export_glb(path, model, variant="Blue")
    assert before == inspect_model(model)
    assert report["artifacts"] == {"glb": path.name}
    assert report["export"] == dict(format="glb", vertices=24, triangles=12, embedded_textures=3,
                                    bytes=path.stat().st_size, variant="Blue", skinned=False, bind_pose_snapshot=False)
    assert bpy.context.scene == original and list(original.objects) == [other]
    assert len(bpy.data.scenes) == 1 and not bpy.data.materials and not bpy.data.meshes
    bpy.data.objects.remove(other, do_unlink=True)
    saved = path.read_bytes()
    try:
        export_glb(path, model, variant="Missing")
        raise AssertionError("Expected an unknown variant to fail")
    except ValueError as error:
        assert "Missing" in str(error)
    assert path.read_bytes() == saved
    check_round_trip(path, model, "Blue")
    model.mesh.free()

    bpy.ops.wm.read_factory_settings(use_empty=True)
    model = arm()
    path = output / "Arm.glb"
    report = export_glb(path, model)
    assert report["export"]["bind_pose_snapshot"] and not report["export"]["skinned"]
    assert report["warnings"] and "Grip" in report["rigging"]["sockets"]
    # The FBX must still contain the original skeleton, weights and socket.
    export_fbx(output / "Arm.fbx", model)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    model = arm()
    check_round_trip(path, model)
    model.mesh.free()
    print("Verified embedded GLB textures, geometry, mounts and static bind-pose export.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
