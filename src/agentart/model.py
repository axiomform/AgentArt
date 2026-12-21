"""Recipe result shared by geometry and texture export."""

from dataclasses import dataclass, field

import numpy as np

from .geometry import MeshBuilder
from .materials import palette
from .profiles import count, number


@dataclass
class Model:
    """One mesh and its bottom-up RGBA8 atlas maps, with optional extra colorways."""

    mesh: MeshBuilder
    base_color: np.ndarray
    metallic_smoothness: np.ndarray
    emission: np.ndarray | None = None
    variants: dict[str, np.ndarray] = field(default_factory=dict)

    @classmethod
    def from_palette(cls, mesh, size=(64, 256), *, emissive=(), diffuse_scale=0.0):
        """Light selected swatches with their original color. Scale only their diffuse RGB bytes."""
        swatches = mesh.swatches
        if not swatches or len(set(swatches)) != len(swatches):
            raise ValueError("from_palette: expected distinct, nonempty swatches")
        width, height = size
        width = count(width, 1, "palette width")
        height = count(height, len(swatches), "palette height")
        scale = number(diffuse_scale, "diffuse_scale")
        if not 0 <= scale <= 1:
            raise ValueError("diffuse_scale must be between 0 and 1")
        lit = set(emissive)
        if not lit.issubset(swatches):
            raise ValueError("from_palette: unknown emissive swatch")
        color, packed = palette(swatches, width, height)
        glow = None
        if lit:
            glow = np.zeros_like(color)
            glow[:, :, 3] = 255
            for i, swatch in enumerate(swatches):
                if swatch in lit:
                    band = slice(i * height // len(swatches), (i + 1) * height // len(swatches))
                    glow[band, :, :3] = swatch.rgb
                    color[band, :, :3] = np.asarray(swatch.rgb) * scale
        return cls(mesh, color, packed, glow)

    def texture_maps(self) -> dict[str, np.ndarray]:
        """Validate the atlas maps and return them by file suffix without copying pixels."""
        maps = {"BaseColor": self.base_color, "MetallicSmoothness": self.metallic_smoothness}
        if self.emission is not None:
            maps["Emission"] = self.emission
        for suffix, pixels in self.variants.items():
            if not isinstance(suffix, str) or not suffix.isidentifier() or suffix in maps:
                raise ValueError(f"Invalid texture suffix '{suffix}'")
            maps[suffix] = pixels
        for channel, pixels in maps.items():
            if not isinstance(pixels, np.ndarray):
                raise ValueError(f"Expected an RGBA8 array for {channel}")
            if pixels.ndim != 3 or pixels.shape[2] != 4 or not pixels.size or pixels.dtype != np.uint8:
                raise ValueError(f"Expected RGBA8 for {channel}, got {pixels.shape} {pixels.dtype}")
        return maps
