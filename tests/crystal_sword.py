"""Self-contained session fixture with an editable guard and two crystal colors."""

from mathutils import Matrix

from agentart.geometry import MeshBuilder, ellipse, section
from agentart.materials import Surface, palette
from agentart.model import Model


WIDTH = 0.67


def sword():
    steel = Surface((175, 212, 235), 0.82, 0.68)
    gold = Surface((221, 166, 72), 0.75, 0.57)
    wrap = Surface((37, 52, 81), 0.0, 0.26)
    blue = Surface((25, 106, 196), 0.27, 0.87)
    swatches = (steel, gold, wrap, blue)
    mesh = MeshBuilder(swatches)

    def loft(sides, sections, surface):
        mesh.loft([section((0, y, 0), (x, z), ellipse(sides)) for y, x, z in sections],
                  [surface] * (len(sections) - 1))

    loft(4, [(0, .061, .027), (.15, .078, .031), (1.12, .041, .018), (1.35, .002, .002)], blue)
    loft(8, [(-.46, .034, .034), (-.28, .029, .029), (0, .036, .036)], wrap)
    loft(8, [(-.51, .035, .035), (-.49, .058, .058), (-.44, .05, .05)], gold)
    for y in (-.42, -.30, -.18, -.06):
        loft(8, [(y, .037, .037), (y + .013, .037, .037)], gold)
    loft(6, [(-.048, .14, .052), (-.01, WIDTH / 2, .062), (.05, WIDTH / 2, .041),
             (.072, .15, .035)], steel)
    loft(6, [(-.09, .025, .04), (.02, .11, .093), (.13, .03, .032)], gold)
    loft(4, [(-.06, .01, .04), (.02, .067, .116), (.11, .01, .04)], blue)
    mesh.mount("Grip", Matrix.Translation((0, -.2, 0)))

    color, packed = palette(swatches, 64, 64)
    bright = Surface((74, 218, 255), 0.27, 0.87)
    variant, _ = palette((steel, gold, wrap, bright), 64, 64)
    return Model(mesh, color, packed, variants={"Ice": variant})
