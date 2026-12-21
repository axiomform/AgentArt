"""Flat-shaded construction in metres, +Y up and +Z forward. Each solid spans successive cross sections."""

from math import cos, isclose, pi, sin, tau

import bmesh
from mathutils import Matrix, Vector

from .materials import SWATCH_CENTER, Surface
from .paths import Paths
from .primitives import Primitives
from .profiles import count as _count, number, point3, polygon, positive, regular_polygon
from .profiles import ellipse as ellipse, section as section  # Original recipe imports.
from .transforms import Transform


# Model (right, up, forward) to Blender (right, forward, up).
BLENDER_AXES = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))


def _triangulate(mesh, axes=BLENDER_AXES):
    """Prepare an owned BMesh. Rebuild normals before choosing ngon diagonals."""
    bmesh.ops.transform(mesh, verts=list(mesh.verts), matrix=axes)
    bmesh.ops.recalc_face_normals(mesh, faces=list(mesh.faces))
    bmesh.ops.triangulate(mesh, faces=list(mesh.faces))


class Frame(Primitives, Paths):
    """A drawing view. Frames share one builder, atlas, skeleton and mount namespace."""

    def __init__(self, builder, transform=Transform()):
        self._builder = builder
        self._transform = transform
        self.swatches = builder.swatches

    def local(self, origin=(0, 0, 0), *, yaw=0, unit=None):
        """The origin is in parent units. Yaw is in radians from +Z toward +X."""
        return Frame(self._builder, self._transform.local(origin, yaw, unit))

    def oriented(self, normal, reference, origin=(0, 0, 0)):
        """Align local +Z to normal and +X to the projected reference."""
        return Frame(self._builder, self._transform.oriented(normal, reference, origin))

    def radial(self, count, phase=0):
        """Yield rotated frames around local Y. Phase is a fraction of an interval."""
        n = _count(count, 1, "radial count")
        phase = number(phase, "radial phase")
        return (self.local(yaw=(i + phase) * tau / n) for i in range(n))

    def linear(self, count, step):
        """Yield equally spaced frames starting at this origin."""
        n = _count(count, 1, "linear count")
        delta = point3(step, "linear step")
        return (self.local(tuple(i * c for c in delta)) for i in range(n))

    def mirrored(self, axis="X"):
        """Return this frame and its reflection across the local coordinate plane."""
        return self, Frame(self._builder, self._transform.mirror(axis))

    def point(self, value):
        return self._transform.point(point3(value, "point"))

    def direction(self, value):
        return self._transform.direction(point3(value, "direction"))

    def mount(self, name: str, pose=None, *, position=None):
        """Place a mount with a local 4x4 pose or a translation in drawing units."""
        if (pose is None) == (position is None):
            raise ValueError("mount: specify exactly one of pose and position")
        if pose is None:
            pose = Matrix.Translation(point3(position, "mount position"))
        if name in self._builder.mounts:
            raise ValueError(f"Duplicate mesh mount '{name}'")
        self._builder.mounts[name] = pose if self is self._builder else self._transform.pose(pose)

    def vertex(self, point, skin=None):
        return self.ring([point], skin)[0]

    def ring(self, points, skin=None):
        """Transform positions exactly once. Weight functions always receive model metres."""
        if self is not self._builder:
            points = [self.point(p) for p in points]
        return self._builder._ring(points, skin)

    def _surfaces(self, size, surfaces, surface, operation):
        if (surfaces is None) == (surface is None):
            raise ValueError(f"{operation}: specify either surface or surfaces")
        if isinstance(surfaces, Surface):
            raise ValueError(f"{operation}: use surface= for one swatch")
        result = [surface] * size if surface is not None else list(surfaces)
        if len(result) != size:
            raise ValueError(f"{operation}: expected {size} surfaces, got {len(result)}")
        for i, value in enumerate(result):
            if value not in self.swatches:
                raise ValueError(f"{operation}: unknown swatch at index {i}: {value!r}")
        return result

    def face(self, points, surface):
        # Keep each polygon well inside its swatch, including at lower mip levels.
        count = len(self.swatches)
        center = (self.swatches.index(surface) + 0.5) / count
        if self._transform.reflected:
            points = list(reversed(points))
        polygon = self._builder.bm.faces.new(points)
        for i, loop in enumerate(polygon.loops):
            index = len(points) - 1 - i if self._transform.reflected else i
            angle = 2 * pi * index / len(points)
            loop[self._builder.uv].uv = (SWATCH_CENTER + 0.06 * cos(angle), center + 0.25 / count * sin(angle))

    def patch(self, points, uvs):
        pairs = list(zip(points, uvs, strict=True))
        if self._transform.reflected:
            pairs.reverse()
        polygon = self._builder.bm.faces.new([p for p, _ in pairs])
        for loop, (_, uv) in zip(polygon.loops, pairs, strict=True):
            loop[self._builder.uv].uv = uv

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

    def fan(self, ring, tip, surfaces=None, *, surface=None):
        """Join existing vertices to a single apex. Face i spans vertices i-1 and i."""
        ring = list(ring)
        if len(ring) < 3 or tip in ring or len(set(ring)) != len(ring):
            raise ValueError("fan: expected a separate apex and at least three distinct ring vertices")
        colors = self._surfaces(len(ring), surfaces, surface, "fan")
        for i, color in enumerate(colors):
            self.face((ring[i - 1], ring[i], tip), color)

    def loft(self, sections, surfaces=None, *, surface=None, skin=None, closed=False, caps=None):
        """Bridge successive equal rings. Closed lofts wrap around without caps."""
        if not isinstance(closed, bool) or (caps is not None and not isinstance(caps, bool)):
            raise ValueError("loft: closed and caps must be booleans")
        if closed and caps:
            raise ValueError("loft: a closed path cannot have caps")
        rows = [[point3(p, f"loft section {i}") for p in row] for i, row in enumerate(sections)]
        minimum = 3 if closed else 2
        if len(rows) < minimum or len(rows[0]) < 3:
            raise ValueError(f"loft: expected at least {minimum} sections of at least three points")
        for i, row in enumerate(rows):
            if len(row) != len(rows[0]):
                raise ValueError(f"loft: section {i} has {len(row)} points, expected {len(rows[0])}")
            if (i or closed) and row == rows[i - 1]:
                raise ValueError(f"loft: section {i} repeats its neighbor (omit a duplicate closing section)")
        colors = self._surfaces(len(rows) if closed else len(rows) - 1, surfaces, surface, "loft")
        size = len(rows[0])
        verts = self.ring((p for row in rows for p in row), skin)
        rings = [verts[i:i + size] for i in range(0, len(verts), size)]
        if not closed and caps is not False:
            self.solid(rings, colors)
        else:
            if closed:
                self.bridge(rings[-1], rings[0], colors[-1])
            for i in range(1, len(rings)):
                self.bridge(rings[i - 1], rings[i], colors[i - 1])

    def loft_profile(self, profile, sections, surfaces=None, *, surface=None, skin=None, caps=True):
        """Place an XZ profile at a sequence of (center, (x_radius, z_radius)) pairs."""
        outline = polygon(profile, "loft_profile")
        rows = []
        for i, spec in enumerate(sections):
            label = f"loft_profile section {i}"
            try:
                center, (rx, rz) = spec
            except (TypeError, ValueError):
                raise ValueError(f"{label}: expected (center, (x_radius, z_radius))") from None
            radii = (positive(rx, label + " x radius"), positive(rz, label + " z radius"))
            rows.append(section(point3(center, label + " center"), radii, outline))
        self.loft(rows, surfaces, surface=surface, skin=skin, caps=caps)

    def stack(self, levels, surfaces=None, *, sides=6, phase=0.5, surface=None, skin=None, caps=True):
        """Loft (height, circumradius) pairs around Y. Steps and overhangs are allowed."""
        rows = []
        for i, level in enumerate(levels):
            try:
                y, r = level
            except (TypeError, ValueError):
                raise ValueError(f"stack level {i}: expected (height, circumradius)") from None
            rows.append(((0, y, 0), (r, r)))
        self.loft_profile(regular_polygon(sides, phase), rows, surfaces, surface=surface, skin=skin, caps=caps)

    def solid(self, rings, surfaces):
        self.face(rings[0], surfaces[0])
        for a, b, surface in zip(rings[:-1], rings[1:], surfaces, strict=True):
            self.bridge(a, b, surface)
        self.face(rings[-1], surfaces[-1])

    def sleeve(self, start, end, bands, surfaces=None, sides=8, *, surface=None, skin=None):
        """Circular sections perpendicular to a limb or shaft, at fractions of its length."""
        # Construct the axis in metres before rounding it to a mathutils vector.
        # This keeps the same precision as a metre-based recipe for small shafts.
        scale = self._transform.scale
        start = Vector(tuple(v * scale for v in point3(start, "sleeve start")))
        end = Vector(tuple(v * scale for v in point3(end, "sleeve end")))
        axis = end - start
        if not axis.length_squared:
            raise ValueError(f"Expected distinct sleeve endpoints, got {start}")
        rotation = Vector((0, 1, 0)).rotation_difference(axis)
        loop = [rotation @ Vector((x, 0, z)) for x, z in regular_polygon(sides)]
        frame = self if scale == 1 else self.local(unit="m")
        rows = []
        for i, (t, radius) in enumerate(bands):
            distance = number(t, f"sleeve band {i} fraction")
            r = positive(radius, f"sleeve band {i} radius") * scale
            rows.append([start + axis * distance + p * r for p in loop])
        frame.loft(rows, surfaces, surface=surface, skin=skin)


class MeshBuilder(Frame):
    def __init__(self, swatches, skeleton=None):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.swatches = swatches
        self.mounts: dict[str, Matrix] = {}
        self.skeleton = skeleton
        if skeleton is not None:
            self.deform = self.bm.verts.layers.deform.new()
            self.groups = {name: i for i, name in enumerate(skeleton.bones)}
        super().__init__(self)

    def free(self):
        """Release the construction mesh when no FBX is needed."""
        self.bm.free()

    def _ring(self, points, skin=None):
        """Assign rigid, per-ring or per-vertex weights before UV and normal splits."""
        if (self.skeleton is None) != (skin is None):
            raise ValueError("Every ring of a rigged mesh requires skin weights and static rings must omit them")
        if skin is None:
            return [self.bm.verts.new(p) for p in points]
        if isinstance(skin, str):
            skin = {skin: 1.0}
        # Resolve all groups before inserting any vertices. Match the float
        # precision of BMVert.co for existing position-dependent skin functions.
        prepared = []
        for point in points:
            co = Vector(point)
            weights = skin(co) if callable(skin) else skin
            if (len(weights) > 4 or not isclose(sum(weights.values()), 1, abs_tol=1e-6)
                    or any(w <= 0 or name not in self.groups for name, w in weights.items())):
                raise ValueError(f"Invalid skin weights at {co}: {weights}")
            prepared.append((co, [(self.groups[name], w) for name, w in weights.items()]))
        verts = []
        for co, weights in prepared:
            v = self.bm.verts.new(co)
            for group, weight in weights:
                v[self.deform][group] = weight
            verts.append(v)
        return verts
