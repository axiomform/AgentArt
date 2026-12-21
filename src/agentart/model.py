"""Recipe result shared by geometry and texture export."""

from dataclasses import dataclass, field

import numpy as np

from .geometry import MeshBuilder


@dataclass
class Model:
    """One mesh and its bottom-up RGBA8 atlas maps, with optional extra colorways."""

    mesh: MeshBuilder
    base_color: np.ndarray
    metallic_smoothness: np.ndarray
    emission: np.ndarray | None = None
    variants: dict[str, np.ndarray] = field(default_factory=dict)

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
