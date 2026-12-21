"""Flat-shaded construction in metres, +Y up and +Z forward. Each solid spans successive cross sections."""

from math import cos, isclose, pi, sin, tau

import bmesh
from mathutils import Matrix, Vector

from .materials import SWATCH_CENTER


# Model (right, up, forward) to Blender (right, forward, up).
BLENDER_AXES = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def _triangulate(mesh, axes=BLENDER_AXES):
    """Prepare an owned BMesh. Rebuild normals before choosing ngon diagonals."""
    bmesh.ops.transform(mesh, verts=list(mesh.verts), matrix=axes)
    bmesh.ops.recalc_face_normals(mesh, faces=list(mesh.faces))
    bmesh.ops.triangulate(mesh, faces=list(mesh.faces))


def ellipse(sides, phase=0.5):
    """A unit profile with a facet (phase 0.5) or a ridge (phase 0) facing +Z."""
    angles = [tau * (i + phase) / sides for i in range(sides)]
    width = max(map(sin, angles))
    depth = max(map(cos, angles))
    return [(sin(a) / width, cos(a) / depth) for a in angles]


def section(center, radii, profile):
    x, y, z = center
    rx, rz = radii
    return [(x + u * rx, y, z + v * rz) for u, v in profile]


class MeshBuilder:
    def __init__(self, swatches, skeleton=None):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.swatches = swatches
        self.mounts: dict[str, Matrix] = {}
        self.skeleton = skeleton
        if skeleton is not None:
            self.deform = self.bm.verts.layers.deform.new()
            self.groups = {name: i for i, name in enumerate(skeleton.bones)}

    def mount(self, name: str, pose: Matrix):
        """Place a named attachment in mesh space."""
        if name in self.mounts:
            raise ValueError(f"Duplicate mesh mount '{name}'")
        self.mounts[name] = pose

    def free(self):
        """Release the construction mesh when no FBX is needed."""
        self.bm.free()

    def vertex(self, point, skin=None):
        return self.ring([point], skin)[0]

    def ring(self, points, skin=None):
        """Assign rigid, per-ring or per-vertex weights before UV and normal splits."""
        if (self.skeleton is None) != (skin is None):
            raise ValueError("Every ring of a rigged mesh requires skin weights and static rings must omit them")
        verts = [self.bm.verts.new(p) for p in points]
        if skin is not None:
            if isinstance(skin, str):
                skin = {skin: 1.0}
            for v in verts:
                weights = skin(v.co) if callable(skin) else skin
                if (len(weights) > 4 or not isclose(sum(weights.values()), 1, abs_tol=1e-6)
                        or any(w <= 0 for w in weights.values())):
                    raise ValueError(f"Invalid skin weights at {v.co}: {weights}")
                for bone, weight in weights.items():
                    v[self.deform][self.groups[bone]] = weight
        return verts

    def face(self, points, surface):
        # The atlas reserves its right quarter for solid swatches. Keep each
        # polygon well inside its stripe, including when sampling smaller mips.
        count = len(self.swatches)
        center = (self.swatches.index(surface) + 0.5) / count
        polygon = self.bm.faces.new(points)
        for i, loop in enumerate(polygon.loops):
            angle = 2 * pi * i / len(points)
            loop[self.uv].uv = (SWATCH_CENTER + 0.06 * cos(angle), center + 0.25 / count * sin(angle))

    def patch(self, points, uvs):
        polygon = self.bm.faces.new(points)
        for loop, uv in zip(polygon.loops, uvs, strict=True):
            loop[self.uv].uv = uv

    def bridge(self, a, b, surface):
        if len(a) != len(b):
            raise ValueError(f"Expected matching ring sizes, got {len(a)} and {len(b)}")
        for i in range(len(a)):
            self.face((a[i - 1], a[i], b[i], b[i - 1]), surface)

    def close_edges(self, rings, lining):
        """Cap the ends of a strip with paired front and back vertices."""
        for ring in (rings[0], rings[-1]):
            for i in range(len(ring) // 2 - 1):
                self.face((ring[i], ring[i + 1], ring[-2 - i], ring[-1 - i]), lining)

    def loft(self, sections, surfaces, *, skin=None):
        self.solid([self.ring(points, skin) for points in sections], surfaces)

    def solid(self, rings, surfaces):
        self.face(rings[0], surfaces[0])
        for a, b, surface in zip(rings[:-1], rings[1:], surfaces, strict=True):
            self.bridge(a, b, surface)
        self.face(rings[-1], surfaces[-1])

    def sleeve(self, start, end, bands, surfaces, sides=8, *, skin=None):
        """Circular sections perpendicular to a limb or shaft, at fractions of its length."""
        start, end = Vector(start), Vector(end)
        axis = end - start
        if not axis.length_squared:
            raise ValueError(f"Expected distinct sleeve endpoints, got {start}")
        rotation = Vector((0, 1, 0)).rotation_difference(axis)
        loop = [rotation @ Vector((sin(a), 0, cos(a)))
                for a in ((i + 0.5) * tau / sides for i in range(sides))]
        self.loft([[start + axis * t + p * radius for p in loop] for t, radius in bands], surfaces, skin=skin)
