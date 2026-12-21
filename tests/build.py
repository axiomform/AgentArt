"""Small deterministic export fixtures for static and rigged meshes."""

from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

from agentart.export import export_fbx
from agentart.geometry import MeshBuilder, ellipse, section
from agentart.humanoid import HumanoidProportions, HumanoidSkeleton
from agentart.materials import Surface, palette
from agentart.model import Model
from agentart.rigging import Skeleton, limb


BRASS = Surface((201, 142, 57), 0.7, 0.4)
IRON = Surface((65, 71, 78), 0.8, 0.3)
SWATCHES = (BRASS, IRON)


def post():
    mesh = MeshBuilder(SWATCHES)
    mesh.loft([section((0, y, 0), (r, r), ellipse(6)) for y, r in
               [(0, 0.2), (0.1, 0.2), (1, 0.07)]], [BRASS, IRON])
    mesh.mount("Top", Matrix.Translation((0, 1, 0)))
    return Model(mesh, *palette(SWATCHES, 32, 64))


def hinge():
    rig = Skeleton()
    rig.add("Base", None, Vector((0, 0, 0)), Vector((0, 1, 0)))
    rig.add("Arm", "Base", Vector((0, 1, 0)), Vector((0, 2, 0)))
    rig.socket("Tip", "Arm", Matrix.Translation((0, 1, 0)))
    mesh = MeshBuilder(SWATCHES, rig)
    limb(mesh, "Base", "Arm", [(0, 0.1)], 0.15, [(1, 0.1)], [IRON, BRASS])
    return Model(mesh, *palette(SWATCHES, 32, 64))


def pulley():
    rig = Skeleton()
    rig.add("Wheel", None, Vector((0, 0, 0)), Vector((0, .15, 0)))
    mesh = MeshBuilder(SWATCHES, rig)
    mm = mesh.local(unit="mm")
    mm.cylinder((0, -28, 0), (0, 28, 0), 30, IRON, skin="Wheel")
    for spoke in mm.radial(6):
        spoke.beam((0, 0, 20), (0, 0, 138), 18, 15, BRASS, skin="Wheel")
    mm.revolve([(130, -18), (150, -18), (142, 0), (150, 18), (130, 18)], IRON, skin="Wheel")
    for i, side in enumerate(mm.mirrored("Y")):
        side.mount(f"Axle{i}", position=(0, 28, 0))
    return Model.from_palette(mesh, size=(32, 64))


def arm():
    body = HumanoidProportions(
        height=1.8, head_height=0.27, head_width=0.2, shoulder_width=0.48, waist_width=0.32,
        belt_height=0.93, knee_height=0.5, foot_spacing=0.28, upper_arm=0.31, forearm=0.25, palm=0.09,
    )
    rig = HumanoidSkeleton(body)
    rig.grip("Grip", ".L")
    mesh = MeshBuilder(SWATCHES, rig)
    limb(mesh, "UpperArm.L", "LowerArm.L", [(0, 0.08)], 0.06, [(1, 0.04)], [BRASS, IRON])
    return Model(mesh, *palette(SWATCHES, 32, 64))


if __name__ == "__main__":
    output = Path(sys.argv[1])
    for name, build in (("Post", post), ("Hinge", hinge), ("Arm", arm), ("Pulley", pulley)):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        paths = export_fbx(output / f"{name}.fbx", build())
        if len(paths) != 3 or any(not path.stat().st_size for path in paths):
            raise RuntimeError(f"Incomplete export for {name}: {paths}")
        print(f"Exported {name} to {output}")
