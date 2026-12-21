# Color, emission and variants

`Surface((r,g,b), metallic, smoothness)` takes sRGB bytes and two values in
[0, 1]. Reuse the same ordered, distinct swatches for mesh and palette.
Arrays are bottom-up RGBA8. `palette(swatches, width, height)` returns base
color and a linear map with metallic in R and smoothness in A.
The exporter handles the GLB channel conversion. Alpha here is not glass.

Use `Model.from_palette(mesh, size=(64, 256))` for plain swatches. To light
any subset, pass those same Surface objects as a sequence. This example
keeps a quarter of their RGB bytes in base color, puts the original RGB in
emission and leaves the other swatches unlit.

```python
model = Model.from_palette(mesh, size=(64, 384), emissive=(crystal, rim), diffuse_scale=.25)
```

The size is (width, height). Give each stripe several rows. The default
diffuse scale for lit swatches is zero. For a different emission hue or a
hand-painted mask, supply the emission array to `Model` directly.

For custom art, keep the right quarter reserved for swatch sampling.
Use `PANEL_WIDTH` and `PANEL_CENTER` from `agentart.materials` for the left
panel. Account for bottom-up rows and leave margins around painted features.

For local coordinates and masks, check the pinned `API.md` for optional
shader channels. On a loft or sweep, `channels=lambda u, v: ((u, v), (v*v, 1))`
adds `LocalUV` and `Controls` after the atlas. Other faces default to zeros.
See `examples/luminous_plume.py` for a rigged example. Raw GLB flips the
second component of both pairs. The preview uses only the atlas for shading.

`Model(..., variants={"Ice": alternate_color})` changes the base color map
only. The chosen key is case-sensitive. A change from blue light to amber
light also needs a new emission map in the recipe. Test that the intended
facets still read when lit. A named light mount does not create a point light.
