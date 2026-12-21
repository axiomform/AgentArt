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
