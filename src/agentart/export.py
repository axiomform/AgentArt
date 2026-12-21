"""Mesh, skeleton and packed texture export for the pinned Blender release."""

from datetime import datetime
from functools import partial
from pathlib import Path
from unittest.mock import patch
from zlib import crc32

import bmesh
import bpy
from io_scene_fbx import export_fbx_bin, fbx_utils
from mathutils import Matrix
import numpy as np

from .model import Model


def export_fbx(path: Path, model: Model) -> tuple[Path, ...]:
    """Write the mesh and sibling PNGs. Export consumes the construction mesh."""
    if path.suffix != ".fbx":
        raise ValueError(f"Expected an .fbx path, got '{path}'")
    if bpy.context.scene.objects:
        raise RuntimeError(f"Expected an empty scene before exporting '{path}'")
    maps = {"BaseColor": model.base_color, "MetallicSmoothness": model.metallic_smoothness}
    if model.emission is not None:
        maps["Emission"] = model.emission
    for suffix, pixels in model.variants.items():
        if not suffix.isidentifier() or suffix in maps:
            raise ValueError(f"Invalid texture suffix '{suffix}' for '{path}'")
        maps[suffix] = pixels
    for channel, pixels in maps.items():
        if pixels.ndim != 3 or pixels.shape[2] != 4 or pixels.dtype != np.uint8:
            raise ValueError(f"Expected RGBA8 for {path.stem}{channel}, got {pixels.shape} {pixels.dtype}")
    textures = []
    for channel, pixels in maps.items():
        texture = path.with_name(f"{path.stem}{channel}.png")
        _save_texture(texture, pixels)
        textures.append(texture)
    _save_mesh(path, model.mesh)
    return path, *textures


def _save_texture(path: Path, pixels: np.ndarray):
    # Arrays are bottom-up RGBA. Base colors are already sRGB and the map's alpha
    # is independent smoothness data. Neither needs a display transform.
    height, width, _ = pixels.shape
    image = bpy.data.images.new(path.stem, width, height, alpha=True, is_data=True)
    image.alpha_mode = "CHANNEL_PACKED"
    image.pixels.foreach_set((pixels.astype(np.float32) / 255).ravel())
    image.file_format = "PNG"
    image.filepath_raw = str(path)
    image.save()


# Write a rig directly in right-handed Y-up FBX coordinates. Baking a change
# of axes into only the geometry would leave the inverse bind matrices behind.
RIG_AXES = Matrix.Diagonal((1, 1, -1, 1))


def _bind(obj, skeleton):
    data = bpy.data.armatures.new("Skeleton")
    rig = bpy.data.objects.new(data.name, data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, bone in skeleton.bones.items():
        edit = data.edit_bones.new(name)
        edit.head = RIG_AXES @ bone.head
        edit.tail = RIG_AXES @ bone.tail
        edit.align_roll(-(RIG_AXES @ bone.forward))
        if bone.parent:
            edit.parent = data.edit_bones[bone.parent]
    bpy.ops.object.mode_set(mode="OBJECT")

    # Match the deform layer indices written by MeshBuilder.
    for name in skeleton.bones:
        obj.vertex_groups.new(name=name)
    obj.parent = rig
    obj.modifiers.new("Skin", "ARMATURE").object = rig
    for name, (parent, local) in skeleton.sockets.items():
        socket = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(socket)
        socket.parent = rig
        socket.parent_type = "BONE"
        socket.parent_bone = parent
        # Blender parents at the tip. Recipes measure from the bone head.
        from_tip = Matrix.Translation((0, -data.bones[parent].length, 0))
        socket.matrix_basis = from_tip @ RIG_AXES @ local @ RIG_AXES
    bpy.context.view_layer.update()


def _save_mesh(path: Path, builder):
    mesh = builder.bm
    rigged = builder.skeleton is not None
    if rigged:
        for vert in mesh.verts:
            if not vert[builder.deform]:
                raise ValueError(f"Unweighted vertex at {vert.co} in {path.stem}")
    # Static models use Blender Z-up and the exporter's baked axis conversion.
    axes = RIG_AXES if rigged else Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    bmesh.ops.transform(mesh, verts=list(mesh.verts), matrix=axes)
    bmesh.ops.recalc_face_normals(mesh, faces=list(mesh.faces))
    bmesh.ops.triangulate(mesh, faces=list(mesh.faces))
    data = bpy.data.meshes.new(path.stem)
    mesh.to_mesh(data)
    builder.free()
    obj = bpy.data.objects.new(path.stem, data)
    bpy.context.collection.objects.link(obj)
    if rigged:
        _bind(obj, builder.skeleton)
    for name, pose in builder.mounts.items():
        mount = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(mount)
        mount.parent = obj
        # Reflect both the parent and the socket axes, preserving unit scale.
        mount.matrix_local = axes @ pose @ axes

    # Blender 4.5 writes wall time and process-randomized hashes into every FBX.
    # Scope both overrides to this export and retain Blender's ID collision handling.
    header = partial(export_fbx_bin.fbx_header_elements, time=datetime(1970, 1, 1, 10))
    allocate = fbx_utils._key_to_uuid

    def stable_id(used, key):
        return allocate(used, crc32(key.encode("utf-8")))

    with (
        patch.object(export_fbx_bin, "fbx_header_elements", header),
        patch.object(fbx_utils, "_key_to_uuid", stable_id),
    ):
        result = bpy.ops.export_scene.fbx(
            filepath=str(path),
            object_types={"MESH", "EMPTY", "ARMATURE"},
            axis_forward="-Z",
            axis_up="Y",
            apply_scale_options="FBX_SCALE_UNITS",
            use_space_transform=not rigged,
            bake_space_transform=not rigged,
            add_leaf_bones=False,
            use_mesh_modifiers=False,
            bake_anim=False,
        )
    if result != {"FINISHED"}:
        raise RuntimeError(f"FBX export failed for {path}: {result}")
