"""Export one inspected bind pose as a self-contained glTF 2.0 binary."""

import json
from pathlib import Path
import struct

import bpy

from .artifacts import staged_outputs
from .channels import UV_NAMES
from .geometry import BLENDER_AXES
from .model import Model
from .scene import model_scene


def _statistics(path, channels):
    # Read just the JSON chunk. Hard normals and UV seams split render
    # vertices, so these counts must come from the exported accessors.
    with path.open("rb") as stream:
        magic, version, length, size, kind = struct.unpack("<4sIII4s", stream.read(20))
        if (magic, version, kind) != (b"glTF", 2, b"JSON") or length != path.stat().st_size:
            raise ValueError(f"Invalid GLB header in '{path}'")
        document = json.loads(stream.read(size))
    images = document["images"]
    if any("bufferView" not in image for image in images) or any("uri" in b for b in document["buffers"]):
        raise ValueError(f"Expected embedded GLB resources in '{path}'")
    mesh, = document["meshes"]
    primitive, = mesh["primitives"]
    accessors = document["accessors"]
    attributes = primitive["attributes"]
    vertices = accessors[attributes["POSITION"]]["count"]
    if channels:
        for i, name in enumerate(UV_NAMES):
            key = f"TEXCOORD_{i}"
            if key not in attributes:
                raise ValueError(f"Missing {key} ({name}) in '{path}'")
            uv = accessors[attributes[key]]
            if (uv["componentType"], uv["type"], uv["count"]) != (5126, "VEC2", vertices):
                raise ValueError(f"Expected float32 pairs for {key} ({name}) in '{path}'")
    return dict(format="glb", bytes=length, embedded_textures=len(images),
                vertices=vertices, triangles=accessors[primitive["indices"]]["count"] // 3)


def write_glb(path, model, mesh, report, *, variant=None):
    """Write into a staging directory using the same inspected triangles as the preview."""
    if variant is not None and variant not in model.variants:
        raise ValueError(f"Unknown color variant '{variant}'. Available: {list(model.variants)}")
    with model_scene(mesh, model, variant=variant, glb=True) as (scene, obj, new):
        window = bpy.context.window
        previous = window.scene
        try:
            window.scene = scene
            # Link mounts only after activation so Blender evaluates their
            # parent transforms before the exporter reads matrix_world.
            for name, pose in model.mesh.mounts.items():
                mount = new(bpy.data.objects, name, None)
                if mount.name != name:
                    raise ValueError(f"Cannot preserve mount name '{name}' in Blender")
                scene.collection.objects.link(mount)
                mount.parent = obj
                mount.matrix_basis = BLENDER_AXES @ pose @ BLENDER_AXES
            bpy.context.view_layer.update()
            result = bpy.ops.export_scene.gltf(
                filepath=str(path), export_format="GLB", use_active_scene=True, export_yup=True,
                export_cameras=False, export_lights=False, export_animations=False, export_skins=False,
            )
            if result != {"FINISHED"}:
                raise RuntimeError(f"GLB export failed for '{path}': {result}")
        finally:
            window.scene = previous

    stats = _statistics(path, report["channels"]["enabled"])
    if stats["triangles"] != report["geometry"]["triangles"]:
        raise ValueError(f"Triangle count changed during GLB export of '{report['name']}'")
    snapshot = model.mesh.skeleton is not None
    if snapshot:
        report["warnings"].append("GLB is a static bind-pose snapshot without bones, skin weights or bone sockets")
    report["export"] = dict(**stats, variant=variant, skinned=False, bind_pose_snapshot=snapshot)
    report["artifacts"]["glb"] = path.name


def export_glb(path: Path, model: Model, *, variant=None) -> dict:
    """Write a single GLB, return its report and leave the recipe mesh available."""
    path = Path(path)
    if path.suffix != ".glb":
        raise ValueError(f"Expected a .glb path, got '{path}'")
    with staged_outputs(model, path.parent, name=path.stem, write_report=False) as (report, mesh, work):
        write_glb(work / path.name, model, mesh, report, variant=variant)
    return report
