"""Build a short-lived studio scene from an inspected mesh in its bind pose."""

from contextlib import contextmanager

import bpy
from mathutils import Vector
import numpy as np


def _texture(tree, new, name, pixels, *, packed=False):
    # Use scene-linear floats so neither Blender's display transform nor alpha
    # premultiplication changes the atlas. Row zero is already at the bottom.
    h, w, _ = pixels.shape
    image = new(bpy.data.images, name, w, h, alpha=True, float_buffer=True, is_data=True)
    data = pixels.astype(np.float32) / 255
    if packed:
        # R holds metallic. Move inverse smoothness into G before discarding alpha.
        data[:, :, 1] = 1 - data[:, :, 3]
    else:
        rgb = data[:, :, :3]
        rgb[:] = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    data[:, :, 3] = 1
    image.pixels.foreach_set(data.ravel())
    image.update()
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    texture.extension = "EXTEND"
    return texture.outputs["Color"]


def _material(new, model, variant, clay):
    material = new(bpy.data.materials, "Preview")
    material.use_nodes = True
    tree = material.node_tree
    shader = tree.nodes.get("Principled BSDF").inputs
    if clay:
        shader["Base Color"].default_value = (0.54, 0.52, 0.49, 1)
        shader["Roughness"].default_value = 0.72
        return material
    color = model.variants[variant] if variant else model.base_color
    tree.links.new(_texture(tree, new, "BaseColor", color), shader["Base Color"])
    packed = _texture(tree, new, "MetallicSmoothness", model.metallic_smoothness, packed=True)
    channels = tree.nodes.new("ShaderNodeSeparateColor")
    tree.links.new(packed, channels.inputs["Color"])
    tree.links.new(channels.outputs["Red"], shader["Metallic"])
    tree.links.new(channels.outputs["Green"], shader["Roughness"])
    if model.emission is not None:
        tree.links.new(_texture(tree, new, "Emission", model.emission), shader["Emission Color"])
        shader["Emission Strength"].default_value = 1.5
    return material


@contextmanager
def preview_scene(mesh, model, *, variant=None, clay=False):
    """Keep all preview data out of the calling scene, including on render failure."""
    owned = []

    def new(collection, *args, **kwargs):
        block = collection.new(*args, **kwargs)
        owned.append(block)
        return block

    def link(data):
        obj = new(bpy.data.objects, data.name, data)
        scene.collection.objects.link(obj)
        return obj

    try:
        scene = new(bpy.data.scenes, "AgentArt Preview")
        scene.world = new(bpy.data.worlds, "Studio")
        scene.world.color = (0.32, 0.35, 0.41)
        data = new(bpy.data.meshes, "Model")
        mesh.to_mesh(data)
        data.materials.append(_material(new, model, variant, clay))
        link(data)
        scene.camera = link(new(bpy.data.cameras, "Camera"))
        scene.camera.data.type = "ORTHO"
        # Camera-local positions, emitter diameters and power for a one-metre model.
        lights = []
        for name, offset, size, energy, color in (
            ("Key", (-1.5, 1.8, 2.0), 2.1, 64, (1.0, 0.90, 0.78)),
            ("Fill", (1.7, 0.5, 1.3), 2.0, 20, (0.62, 0.79, 1.0)),
            ("Rim", (0.8, 1.4, -1.5), 1.6, 66, (0.78, 0.88, 1.0)),
        ):
            light = new(bpy.data.lights, name, "AREA")
            light.color = color
            lights.append((link(light), Vector(offset), size, energy))
        yield scene, lights
    finally:
        bpy.data.batch_remove(owned)
