"""Radial bands and swept tubes built from shared section rings."""

from math import atan2, cos, sin, tau

from mathutils import Matrix, Vector

from .profiles import count, number, point3, polygon, positive


def _transport(path, closed, reference):
    """Parallel transport a cross-section, distributing any loop twist by arc length."""
    edges = [b - a for a, b in zip(path, path[1:])]
    if closed:
        edges.append(path[0] - path[-1])
    if any(not edge.length_squared for edge in edges):
        raise ValueError("sweep: path points must be distinct from their neighbors, including at the seam")
    directions = [edge.normalized() for edge in edges]
    if closed:
        tangents = [directions[i - 1] + d for i, d in enumerate(directions)]
    else:
        tangents = [directions[0], *(a + b for a, b in zip(directions, directions[1:])), directions[-1]]
    for i, tangent in enumerate(tangents):
        if tangent.length < 1e-6:
            raise ValueError(f"sweep: path reverses direction at point {i}")
        tangent.normalize()

    first = tangents[0]
    if reference is None:
        reference = (1, 0, 0) if abs(first.x) < .999 else (0, 0, 1)
    ref = Vector(point3(reference, "sweep reference")).normalized()
    y = first.cross(ref)
    if y.length < 1e-6:
        raise ValueError("sweep: reference must be nonzero and not parallel to the initial tangent")
    x_axes = [y.normalized().cross(first)]
    for a, b in zip(tangents, tangents[1:]):
        x_axes.append(a.rotation_difference(b) @ x_axes[-1])
    if closed:
        end = tangents[-1].rotation_difference(first) @ x_axes[-1]
        angle = atan2(first.dot(end.cross(x_axes[0])), end.dot(x_axes[0]))
        total = sum(edge.length for edge in edges)
        distance = 0
        for i, tangent in enumerate(tangents):
            x_axes[i] = Matrix.Rotation(angle * distance / total, 3, tangent) @ x_axes[i]
            distance += edges[i].length
    for t, x in zip(tangents, x_axes):
        y = t.cross(x).normalized()
        yield y.cross(t), y


class Paths:
    def sweep(self, path, profile, surface, *, radius=1, reference=None, closed=False, caps=None,
              skin=None, channels=None):
        """Carry an XY outline along a polyline. Omit the closing point on loops."""
        points = [Vector(point3(p, f"sweep path {i}")) for i, p in enumerate(path)]
        minimum = 3 if closed else 2
        if len(points) < minimum:
            raise ValueError(f"sweep: expected at least {minimum} path points")
        outline = polygon(profile, "sweep")
        radius = positive(radius, "sweep radius")
        rows = []
        for center, (x, y) in zip(points, _transport(points, closed, reference), strict=True):
            rows.append([center + (x * u + y * v) * radius for u, v in outline])
        self.loft(rows, surface=surface, closed=closed, caps=caps, skin=skin, channels=channels)

    def revolve(self, profile, surface, *, segments=32, phase=0, skin=None):
        """Spin a closed (radius, height) outline around Y. Use stack for capped axial solids."""
        outline = polygon(profile, "revolve")
        segments = count(segments, 3, "revolve segments")
        phase = number(phase, "revolve phase")
        if any(r <= 0 for r, h in outline):
            raise ValueError("revolve: each radius must be positive")
        sections = []
        for i in range(segments):
            a = (i + phase) * tau / segments
            sections.append([(sin(a) * r, h, cos(a) * r) for r, h in outline])
        self.loft(sections, surface=surface, skin=skin, closed=True)

    def torus(self, center, radius, tube_radius, surface, *, segments=32, sides=8, skin=None):
        """A round tube in local XY. The first section is above the center."""
        x, y, z = point3(center, "torus center")
        radius = positive(radius, "torus radius")
        tube = positive(tube_radius, "torus tube_radius")
        if tube >= radius:
            raise ValueError("torus: tube_radius must be smaller than radius")
        segments = count(segments, 3, "torus segments")
        sides = count(sides, 3, "torus sides")
        angles = [tau * (i + .5) / sides for i in range(sides)]
        profile = [(radius + tube * cos(b), tube * sin(b)) for b in angles]
        sections = []
        for i in range(segments):
            a = tau * i / segments
            sections.append([(x + sin(a)*r, y + cos(a)*r, z + offset) for r, offset in profile])
        self.loft(sections, surface=surface, skin=skin, closed=True)
