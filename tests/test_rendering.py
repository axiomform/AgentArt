"""Check orientation, atlas sampling, camera reuse and export after preview."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
import numpy as np

from agentart.export import export_fbx
from agentart.geometry import MeshBuilder
from agentart.inspection import inspect_model, inspected_mesh
from agentart.materials import Surface, palette
from agentart.model import Model
from agentart.rendering import render_preview
from agentart.scene import preview_scene


def build():
    # Front seen from +Z. The +X corner appears on the viewer's left.
    brass = Surface((192, 134, 51), 0.75, 0.4)
    mesh = MeshBuilder([brass])
    back, front = [mesh.ring([(1, 0, z), (-1, 0, z), (-1, 2, z), (1, 2, z)]) for z in (-0.3, 0.3)]
    mesh.face(back, brass)
    mesh.bridge(back, front, brass)
    mesh.patch(front, [(0, 0), (0.75, 0), (0.75, 1), (0, 1)])
    color, packed = palette(mesh.swatches, 64, 64)
    emission = np.zeros_like(color)
    color[:, :48, :3] = 0
    packed[:, :48, 0] = 0
    color[:32, :24, :3] = (192, 0, 0)
    color[32:, :48, :3] = (0, 192, 0)
    emission[:32, 24:48] = (0, 0, 192, 255)
    return Model(mesh, color, packed, emission)


def read(path, size):
    image = bpy.data.images.load(str(path))
    try:
        assert tuple(image.size) == (size, size)
        pixels = np.empty((size, size, 4), np.float32)
        image.pixels.foreach_get(pixels.ravel())
        return pixels
    finally:
        bpy.data.images.remove(image)


def check(directory):
    model = build()
    before = inspect_model(model)
    with inspected_mesh(model) as (_, mesh), preview_scene(mesh, model) as (scene, _):
        # The final texel belongs to the solid swatch, independent of lighting.
        mr = bpy.data.images["MetallicSmoothness"].pixels[-4:]
        assert np.allclose(mr[:2], [191 / 255, 1 - 102 / 255])
        assert np.isclose(bpy.data.images["BaseColor"].pixels[-4], 0.527115, atol=1e-5)

    original_scene = bpy.context.scene
    report = render_preview(model, directory, size=160, glb=True)
    assert report["artifacts"] == {"glb": "Model.glb", "preview": "Preview.png"}
    assert report["export"]["bytes"] == (directory / "Model.glb").stat().st_size
    assert report == json.loads((directory / "Report.json").read_text(encoding="utf-8"))
    assert before == inspect_model(model)
    views = report["preview"]["views"]
    assert list(views) == ["Front", "ThreeQuarter", "Side", "Back"]
    for view in views.values():
        path = directory / view["file"]
        assert b"tEXtRenderTime\0" not in path.read_bytes()
        pixels = read(path, 160)
        y, x = np.where(pixels[:, :, 3] > 0.5)
        assert min(y.min(), x.min()) > 5 and max(y.max(), x.max()) < 155
    front = read(directory / "Front.png", 160)
    assert front[44, 44, 0] > 0.5 and front[44, 116, 2] > 0.5 and front[116, 44, 1] > 0.5
    sheet = read(directory / "Preview.png", 320)
    assert np.allclose(sheet[204, 44], front[44, 44], atol=0.01)

    # Failed inspection publishes fresh diagnostics, leaving successful
    # images and GLB bytes untouched and unlisted by the new report.
    with TemporaryDirectory() as temp:
        files = [Path(temp) / name for name in ("Preview.png", "Model.glb")]
        for file in files:
            file.write_bytes(b"previous")
        color = model.base_color
        model.base_color = color[:, :, :3]
        try:
            render_preview(model, Path(temp), size=160, glb=True)
            raise AssertionError("Invalid atlas accepted")
        except ValueError as error:
            assert "RGBA8" in str(error)
        finally:
            model.base_color = color
        invalid = json.loads((Path(temp) / "Report.json").read_text(encoding="utf-8"))
        assert invalid["errors"] and not invalid["artifacts"]
        assert all(file.read_bytes() == b"previous" for file in files)

    for vertex in model.mesh.bm.verts:
        vertex.co.x *= 0.5
        vertex.co.y *= 0.5
    locked = render_preview(model, directory / "Clay", size=160, clay=True, frame_from=directory / "Report.json")
    assert locked["artifacts"] == {"preview": "Preview.png"} and "export" not in locked
    assert locked["preview"]["views"] == views
    clay = read(directory / "Clay" / "Front.png", 160)
    assert clay[44, 44, 3] == 0 and clay[44, 80, 3] == 1 and clay[116, 80, 3] == 0
    assert bpy.context.scene == original_scene and not original_scene.objects
    assert len(bpy.data.scenes) == 1 and not bpy.data.materials and not bpy.data.meshes
    export_fbx(directory / "AfterPreview.fbx", model)
    print("Verified preview orientation, maps, framing and export after rendering.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
