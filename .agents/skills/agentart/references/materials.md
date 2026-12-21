# Color, emission and variants

`Surface((r,g,b), metallic, smoothness)` takes sRGB bytes and two values in
[0, 1]. Reuse the same ordered, distinct swatches for mesh and palette.
Arrays are bottom-up RGBA8. `palette(swatches, width, height)` returns base
color and a linear map with metallic in R and smoothness in A.
The exporter handles the GLB channel conversion. Alpha here is not glass.

For a luminous final swatch, build an emission map in sRGB. This example
retains a dark surface beneath the light and leaves every other stripe unlit.

```python
import numpy as np

color, packed = palette(mesh.swatches, 64, 256)
start = len(color) * (len(mesh.swatches) - 1) // len(mesh.swatches)
glow = np.zeros_like(color)
glow[:, :, 3] = 255
glow[start:, :, :3] = (35, 181, 255)
model = Model(mesh, color, packed, emission=glow)
```

For custom art, keep the right quarter reserved for swatch sampling.
Use `PANEL_WIDTH` and `PANEL_CENTER` from `agentart.materials` for the left
panel. Account for bottom-up rows and leave margins around painted features.

`Model(..., variants={"Ice": alternate_color})` changes the base color map
only. The chosen key is case-sensitive. A change from blue light to amber
light also needs a new emission map in the recipe. Test that the intended
facets still read when lit. A named light mount does not create a point light.
