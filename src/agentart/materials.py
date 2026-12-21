"""Pack sRGB colors and linear surface parameters for MeshBuilder's solid faces."""

from typing import NamedTuple

import numpy as np


# The left panel is available to custom UVs. Solid faces sample the swatches on the right.
PANEL_WIDTH = 0.75
PANEL_CENTER = PANEL_WIDTH / 2
SWATCH_CENTER = (1 + PANEL_WIDTH) / 2


class Surface(NamedTuple):
    rgb: tuple[int, int, int]
    metallic: float
    smoothness: float


def paint(color, packed, region, surface):
    color[region] = (*surface.rgb, 255)
    packed[region] = (round(surface.metallic * 255), 0, 0, round(surface.smoothness * 255))


def palette(swatches, width, height):
    color = np.empty((height, width, 4), dtype=np.uint8)
    packed = np.empty_like(color)
    for i, surface in enumerate(swatches):
        start = i * height // len(swatches)
        end = (i + 1) * height // len(swatches)
        paint(color, packed, np.s_[start:end, :], surface)
    return color, packed
