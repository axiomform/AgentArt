# Shape and attachments

Recipes run inside the pinned Blender Python. Use metres, +X right, +Y up,
+Z forward. The front camera looks from +Z, so +X appears on the image's
left. Keep the object origin meaningful, for example at the grip or floor.
Choose an overall envelope and design the negative spaces before trim.
Use local Python helpers for repeated sections, symmetry and rotated pieces.

```python
from mathutils import Matrix
from agentart.geometry import MeshBuilder, ellipse, section
from agentart.materials import Surface, palette
from agentart.model import Model

def build():
    brass = Surface((205, 139, 59), 0.75, 0.43)
    ink = Surface((20, 45, 73), 0.12, 0.38)
    mesh = MeshBuilder((brass, ink))
    profile = ellipse(6)
    rows = [(0, 0.11), (0.03, 0.14), (0.19, 0.10), (0.21, 0.11)]
    mesh.loft([section((0, y, 0), (r, r), profile) for y, r in rows],
              [brass, ink, brass])
    mesh.mount("Top", Matrix.Translation((0, 0.21, 0)))
    return Model(mesh, *palette(mesh.swatches, 32, 64))
```

- `ellipse(n)` puts a facet toward +Z. Use `ellipse(n, 0)` for a ridge.
  `section` maps a profile into XZ. For an exact circumradius, generate
  sine/cosine points yourself since ellipse normalizes the two axes separately.
- `loft` connects equal-size rings and caps both ends. Supply one surface per
  interval. For a true apex connect the last ring to one vertex with triangles.
  A ring of coincident vertices produces zero-area faces.
- `mesh.sleeve(start, end, [(0, r1), (1, r2)], [surface], sides=8)` follows a
  segment. Band positions are fractions. For continuous bent tubes use shared
  `ring` and `bridge` loops with consistent index order instead of internal caps.
- Use `face` for each solid swatch or `patch` with one UV per vertex.
  Author mesh mounts as named 4×4 mesh-space transforms. The GLB converter
  reflects Z. Leave the original recipe coordinates intact.
- For skinning see the selected checkout's `API.md` and `tests/build.py`.
  Build the skeleton first. Give every vertex up to four positive weights
  summing to one. GLB saves only the static bind pose and mesh mounts.
