"""Edit this single-file recipe and run session build."""

from agentart.geometry import MeshBuilder, ellipse, section
from agentart.materials import Surface, palette
from agentart.model import Model


def build():
    crystal = Surface((46, 155, 225), 0.25, 0.8)
    mesh = MeshBuilder([crystal])
    mesh.loft([section((0, y, 0), (r, r), ellipse(6))
               for y, r in [(0, 0.12), (0.12, 0.24), (0.55, 0.24), (0.8, 0.03)]],
              [crystal] * 3)
    return Model(mesh, *palette(mesh.swatches, 32, 64))
