"""Closed solids built from local sections on the caller's construction mesh."""

from math import cos, hypot, pi, sin

from mathutils import Vector

from .profiles import count, number, point3, polygon, positive, rectangle, regular_polygon


def _segment(start, end, name):
    a = point3(start, f"{name} start")
    b = point3(end, f"{name} end")
    if a == b:
        raise ValueError(f"{name}: expected distinct start and end points")
    return a, b


class Primitives:
    def box(self, center, size, surface, *, skin=None):
        """An axis-aligned box given its full local X, Y and Z dimensions."""
        x, y, z = point3(center, "box center")
        w, h, d = point3(size, "box size")
        corners = rectangle(w, h)
        half = positive(d, "box depth") / 2
        rows = [[(x + u, y + v, t) for u, v in corners] for t in (z - half, z + half)]
        self.loft(rows, surface=surface, skin=skin)

    def cylinder(self, start, end, radius, surface, *, sides=8, skin=None):
        """A straight sleeve with a constant circumradius."""
        a, b = _segment(start, end, "cylinder")
        r = positive(radius, "cylinder radius")
        self.sleeve(a, b, [(0, r), (1, r)], surface=surface, sides=count(sides, 3, "cylinder sides"), skin=skin)

    def cone(self, start, end, radius, surface, *, top_radius=0, sides=8, skin=None):
        """A frustum, or a cone with a single apex at end when top_radius is zero."""
        a, b = _segment(start, end, "cone")
        radius = positive(radius, "cone radius")
        sides = count(sides, 3, "cone sides")
        top_radius = number(top_radius, "cone top_radius")
        if top_radius < 0:
            raise ValueError("cone top_radius must be nonnegative")
        if top_radius:
            self.sleeve(a, b, [(0, radius), (1, top_radius)], surface=surface, sides=sides, skin=skin)
            return
        self._surfaces(1, None, surface, "cone")
        start = Vector(a)
        rotation = Vector((0, 1, 0)).rotation_difference(Vector(b) - start)
        base = [start + (rotation @ Vector((x, 0, z))) * radius for x, z in regular_polygon(sides)]
        *ring, tip = self.ring([*base, b], skin)
        self.face(ring[::-1], surface)
        self.fan(ring, tip, surface=surface)

    def ellipsoid(self, center, radii, surface, *, segments=12, rings=8, skin=None):
        """Sample meridians around +Y and latitude intervals between two single poles."""
        x, y, z = point3(center, "ellipsoid center")
        rx, ry, rz = [positive(v, "ellipsoid radii") for v in point3(radii, "ellipsoid radii")]
        segments = count(segments, 3, "ellipsoid segments")
        rings = count(rings, 2, "ellipsoid rings")
        self._surfaces(1, None, surface, "ellipsoid")
        profile = regular_polygon(segments, phase=0)
        points = [(x, y - ry, z)]
        for i in range(1, rings):
            latitude = pi * (i / rings - 0.5)
            scale, height = cos(latitude), y + ry * sin(latitude)
            points.extend((x + u * rx * scale, height, z + v * rz * scale) for u, v in profile)
        points.append((x, y + ry, z))
        bottom, *body, top = self.ring(points, skin)
        loops = [body[i:i + segments] for i in range(0, len(body), segments)]
        self.fan(loops[0][::-1], bottom, surface=surface)
        for a, b in zip(loops, loops[1:]):
            self.bridge(a, b, surface)
        self.fan(loops[-1], top, surface=surface)

    def extrude(self, profile, depth, surface, *, skin=None):
        """Extend a simple XY outline symmetrically along local Z."""
        outline = polygon(profile, "extrude")
        half = positive(depth, "extrude depth") / 2
        self.loft([[(x, y, z) for x, y in outline] for z in (-half, half)], surface=surface, skin=skin)

    def beam(self, start, end, width, depth, surface, *, reference=None, skin=None):
        """Project reference onto the cross-section to choose the width direction."""
        a, b = _segment(start, end, "beam")
        axis = tuple(y - x for x, y in zip(a, b))
        length = hypot(*axis)
        if reference is None:
            reference = (1, 0, 0) if abs(axis[0]) < 0.999 * length else (0, 0, 1)
        try:
            frame = self.oriented(normal=axis, reference=reference, origin=a)
        except ValueError as error:
            raise ValueError(f"beam: {error}") from error
        size = positive(width, "beam width"), positive(depth, "beam depth"), length
        frame.box((0, 0, length / 2), size, surface, skin=skin)
