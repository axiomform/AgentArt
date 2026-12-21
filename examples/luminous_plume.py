"""A flexible light in a rigid ferrule. Geometry in mm, rig and skin in metres."""

from mathutils import Vector

from agentart.geometry import MeshBuilder
from agentart.materials import Surface
from agentart.model import Model
from agentart.profiles import regular_polygon
from agentart.rigging import Skeleton


STEEL = Surface((37, 58, 77), .74, .38)
BRONZE = Surface((121, 63, 31), .7, .42)
BRASS = Surface((216, 144, 56), .73, .46)
EDGE = Surface((255, 211, 121), .62, .52)
LIGHT = tuple(Surface(rgb, .02, .55) for rgb in (
    (255, 239, 152), (255, 204, 77), (255, 158, 36), (255, 106, 19), (246, 60, 12), (212, 32, 9)))


def ferrule(mm):
    # Turn the upper lip back into the socket. Leave both extra UV sets at zero.
    mm.stack([(0, 42), (4, 48), (10, 48), (13, 44), (18, 44), (21, 46),
              (45, 49), (48, 51), (52, 51), (55, 55), (63, 55), (67, 51), (67, 38), (49, 34)],
             [BRONZE, BRASS, EDGE, BRONZE, BRASS, STEEL, BRASS, BRONZE, EDGE, BRASS, EDGE, BRASS, STEEL],
             sides=12, skin="Ferrule")
    for side in mm.radial(6):
        side.local((0, 33, 46)).extrude([(0, -10), (7, 0), (0, 11), (-7, 0)], 5, BRASS, skin="Ferrule")


def skin(p):
    if p.y <= .10:
        return {"Ferrule": 1}
    if p.y >= .16:
        return {"Plume": 1}
    t = (p.y - .10) / .06
    return {"Ferrule": 1 - t, "Plume": t}


def build():
    rig = Skeleton()
    joint = Vector((0, .10, 0))
    rig.add("Ferrule", None, Vector((0, 0, 0)), joint)
    rig.add("Plume", "Ferrule", joint, Vector((.016, .282, .012)))
    mesh = MeshBuilder((STEEL, BRONZE, BRASS, EDGE, *LIGHT), rig)
    mm = mesh.local(unit="mm")
    ferrule(mm)
    # U wraps around the profile and V runs along the plume. This recipe
    # uses Controls for quadratic flex and a binary region mask.
    sections = [
        ((0, 58, 0), (38, 38)), ((0, 86, 0), (41, 39)), ((-7, 114, 3), (44, 38)),
        ((-10, 142, 7), (39, 33)), ((-4, 170, 6), (31, 26)), ((12, 198, 1), (24, 19)),
        ((28, 226, -4), (16, 13)), ((32, 254, 0), (8, 7)), ((16, 282, 12), (1, 1)),
    ]
    mm.loft_profile(regular_polygon(12), sections, [LIGHT[i] for i in (0, 1, 2, 2, 3, 3, 4, 5)],
                    skin=skin, channels=lambda u, v: ((u, v), (v * v, 1)))
    return Model.from_palette(mesh, emissive=LIGHT, diffuse_scale=.25)


if __name__ == "__main__":
    from pathlib import Path
    import sys

    from agentart.export import export_fbx

    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    for path in export_fbx(output / "LuminousPlume.fbx", build()):
        print(path)
