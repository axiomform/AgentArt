"""Render a four-view PNG sheet and a machine-readable report in one Blender process."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import blf
import bpy
import imbuf
from mathutils import Matrix, Vector
import numpy as np

from .geometry import BLENDER_AXES
from .inspection import inspected_mesh
from .model import Model
from .scene import preview_scene


# Directions from target to camera in Blender Z-up space. Front faces recipe +Z.
LAYOUTS = {
    "standard": (
        ("Front", "FRONT", (0, 1, 0)),
        ("ThreeQuarter", "THREE-QUARTER", (0.7, 1, 0.46)),
        ("Side", "SIDE", (1, 0, 0)),
        ("Back", "BACK", (0, -1, 0)),
    ),
    "overview": (
        ("Top", "TOP", (0, 0, 1)),
        ("FrontHigh", "FRONT OBLIQUE", (0.7, 1, 1.45)),
        ("SideHigh", "SIDE OBLIQUE", (1, 0, 0.85)),
        ("BackHigh", "BACK OBLIQUE", (-0.7, -1, 1.45)),
    ),
}


def _frame(camera, lights, points, direction, locked, name, warnings):
    # Look straight down with +Z forward pointing up the plan.
    rotation = Matrix.Identity(3)
    if direction != (0, 0, 1):
        rotation = (-Vector(direction)).to_track_quat("-Z", "Y").to_matrix()
    projected = points @ np.asarray(rotation)
    low, high = projected.min(axis=0), projected.max(axis=0)
    if locked is None:
        span = float((high - low).max())
        target = rotation @ Vector((low + high) / 2)
        scale = max(float((high - low)[:2].max()), 0.2 * span) * 1.22
    else:
        target = BLENDER_AXES @ Vector(locked["target"])
        scale = float(locked["scale"])
        span = float(locked["span"])
        if not np.isfinite([*target, scale, span]).all() or min(scale, span) <= 0:
            raise ValueError("Invalid locked camera framing")
        center = np.asarray(rotation.transposed() @ target)
        if (np.maximum(high - center, center - low) > (scale / 2, scale / 2, 2.999 * span)).any():
            warnings.append(f"Geometry extends beyond the locked {name} frame")
    camera.rotation_euler = rotation.to_euler()
    camera.location = target + rotation @ Vector((0, 0, 3 * span))
    camera.data.clip_start = 0.001 * span
    camera.data.clip_end = 6 * span
    camera.data.ortho_scale = scale
    for light, offset, size, energy in lights:
        delta = rotation @ offset * span
        light.location = target + delta
        light.rotation_euler = (-delta).to_track_quat("-Z", "Y").to_euler()
        light.data.size = size * span
        light.data.energy = energy * span ** 2
    return dict(target=list(BLENDER_AXES @ target), scale=scale, span=span)


def _save_png(path, pixels):
    # Reuse the display pixels without Blender's per-run date, memory and timing metadata.
    height, width, _ = pixels.shape
    image = bpy.data.images.new(path.stem, width, height, alpha=True, is_data=True)
    try:
        image.pixels.foreach_set(pixels.ravel())
        image.file_format = "PNG"
        image.filepath_raw = str(path)
        image.save()
    finally:
        bpy.data.images.remove(image)


def _sheet(directory, size, layout):
    # PNG pixels are display-encoded, straight RGBA. Keep each source transparent
    # and give the combined sheet a contrasting studio backdrop.
    y, x = np.ogrid[-1:1:size*1j, -1:1:size*1j]
    glow = np.clip(1 - 0.55 * x**2 - 0.45 * (y - 0.25)**2, 0, 1)
    background = ([38, 47, 61] + glow[:, :, None] * [47, 48, 54]) / 255
    sheet = np.ones((2 * size, 2 * size, 4), dtype=np.float32)
    pixels = np.empty((size, size, 4), dtype=np.float32)
    for index, (name, _, _) in enumerate(layout):
        path = directory / f"{name}.png"
        image = bpy.data.images.load(str(path))
        try:
            image.pixels.foreach_get(pixels.ravel())
        finally:
            bpy.data.images.remove(image)
        _save_png(path, pixels)
        left, bottom = index % 2 * size, (1 - index // 2) * size
        alpha = pixels[:, :, 3:]
        sheet[bottom:bottom+size, left:left+size, :3] = pixels[:, :, :3] * alpha + background * (1 - alpha)
    sheet[size-1:size+1, :, :3] = sheet[:, size-1:size+1, :3] = 0.08
    path = directory / "Preview.png"
    _save_png(path, sheet)
    buffer = imbuf.load(str(path))
    try:
        with blf.bind_imbuf(0, buffer):
            blf.size(0, max(8, size * 0.028))
            blf.color(0, 0.72, 0.79, 0.88, 1)
            for index, (_, label, _) in enumerate(layout):
                blf.position(0, (index % 2 + 0.04) * size, (1.935 - index // 2) * size, 0)
                blf.draw_buffer(0, label)
        imbuf.write(buffer, filepath=str(path))
    finally:
        buffer.free()


def _render(scene, lights, mesh, directory, size, layout, frames, warnings):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.max_bounces = 2
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Khronos PBR Neutral"
    points = np.array([tuple(v.co) for v in mesh.verts])
    views = {}
    for name, _, direction in layout:
        locked = frames[name] if frames is not None else None
        views[name] = _frame(scene.camera, lights, points, direction, locked, name, warnings)
        views[name]["file"] = f"{name}.png"
        scene.render.filepath = str(directory / views[name]["file"])
        if bpy.ops.render.render(scene=scene.name, write_still=True) != {"FINISHED"}:
            raise RuntimeError(f"Failed to render {name}")
    _sheet(directory, size, layout)
    return views


def render_preview(model: Model, directory: Path, *, name=None, size=512, layout="standard", variant=None,
                   clay=False, frame_from=None):
    """Write transparent views, Preview.png and Report.json while retaining the original model."""
    if layout not in LAYOUTS:
        raise ValueError(f"Expected one of {list(LAYOUTS)}, got '{layout}'")
    if not isinstance(size, int) or not 128 <= size <= 2048:
        raise ValueError("Expected a view size between 128 and 2048 pixels")
    if variant and (clay or variant not in model.variants):
        raise ValueError(f"Cannot preview variant '{variant}' with clay={clay}. Available: {list(model.variants)}")
    frames = None
    if frame_from is not None:
        previous = json.loads(Path(frame_from).read_text(encoding="utf-8"))["preview"]
        if previous["layout"] != layout:
            raise ValueError(f"Expected a {layout} preview report at '{frame_from}'")
        frames = previous["views"]
    directory = Path(directory).resolve()
    directory.mkdir(exist_ok=True, parents=True)
    with inspected_mesh(model) as (report, mesh), TemporaryDirectory(dir=directory) as temp:
        work = Path(temp)
        report["name"] = name or directory.name
        if not report["errors"]:
            with preview_scene(mesh, model, variant=variant, clay=clay) as (scene, lights):
                views = _render(scene, lights, mesh, work, size, LAYOUTS[layout], frames, report["warnings"])
            report["preview"] = dict(size=size, layout=layout, variant=variant, clay=clay,
                                     views=views, sheet="Preview.png")
        path = work / "Report.json"
        path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        for image in work.glob("*.png"):
            image.replace(directory / image.name)
        path.replace(directory / path.name)
    if report["errors"]:
        raise ValueError(f"Invalid model in {directory / 'Report.json'}: {', '.join(report['errors'])}")
    return report
