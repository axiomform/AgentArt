"""Reusable 2D outlines. Phase is a fraction of one angular step."""

from math import cos, isfinite, sin, tau
from numbers import Integral, Real


def number(value, name):
    if isinstance(value, bool) or not isinstance(value, Real) or not isfinite(value):
        raise ValueError(f"{name}: expected a finite number, got {value!r}")
    return float(value)


def positive(value, name):
    value = number(value, name)
    if value <= 0:
        raise ValueError(f"{name}: expected a positive value, got {value}")
    return value


def count(value, minimum, name):
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name}: expected an integer >= {minimum}, got {value!r}")
    return int(value)


def point3(value, name):
    try:
        x, y, z = value
    except (ValueError, TypeError):
        raise ValueError(f"{name}: expected three coordinates, got {value!r}") from None
    return number(x, name), number(y, name), number(z, name)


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


def regular_polygon(sides, phase=0.5):
    """Unit circumradius, with the first corner at +Z when phase is zero."""
    sides = count(sides, 3, "regular_polygon sides")
    phase = number(phase, "regular_polygon phase")
    angles = [(i + phase) * tau / sides for i in range(sides)]
    return [(sin(a), cos(a)) for a in angles]


def rectangle(width=2, height=2):
    x, y = positive(width, "rectangle width") / 2, positive(height, "rectangle height") / 2
    return [(-x, -y), (x, -y), (x, y), (-x, y)]


def chamfered_rectangle(width=2, height=2, chamfer=0.25):
    """Cut the same distance along both edges at every corner."""
    x, y = positive(width, "rectangle width") / 2, positive(height, "rectangle height") / 2
    c = positive(chamfer, "chamfered_rectangle chamfer")
    if c >= min(x, y):
        raise ValueError("chamfer must be less than half the shorter side")
    return [(-x+c, -y), (x-c, -y), (x, -y+c), (x, y-c),
            (x-c, y), (-x+c, y), (-x, y-c), (-x, -y+c)]


def star(points, outer_radius=1, inner_radius=0.5, phase=0):
    """Alternating tips and valleys. Phase is in steps between outer tips."""
    points = count(points, 3, "star points")
    outer = positive(outer_radius, "star outer_radius")
    inner = positive(inner_radius, "star inner_radius")
    if inner >= outer:
        raise ValueError("star inner_radius must be smaller than outer_radius")
    outline = regular_polygon(points * 2, number(phase, "star phase") * 2)
    return [(x * r, y * r) for (x, y), r in zip(outline, (outer, inner) * points)]


def _turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def polygon(points, name="polygon"):
    """A simple 2D loop in either winding, with an implicit closing edge."""
    try:
        outline = [(number(x, name), number(y, name)) for x, y in points]
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError(f"{name}: expected a sequence of finite 2D points") from error
    if len(outline) < 3:
        raise ValueError(f"{name}: expected at least three points")
    if len(set(outline)) != len(outline):
        raise ValueError(f"{name}: repeated profile point (omit the closing point)")

    edges = list(zip(outline, outline[1:] + outline[:1]))
    for i, (a, b) in enumerate(edges):
        # Adjacent edges share one point. They may continue in a straight line but may not double back.
        previous = outline[i - 1]
        if _turn(previous, a, b) == 0 and any((a[k] - previous[k]) * (b[k] - a[k]) < 0 for k in (0, 1)):
            raise ValueError(f"{name}: overlapping edges at point {i}")
        for j in range(i + 2, len(edges)):
            if i == 0 and j == len(edges) - 1:
                continue
            c, d = edges[j]
            if any(max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k]) for k in (0, 1)):
                continue
            if _turn(a, b, c) * _turn(a, b, d) <= 0 and _turn(c, d, a) * _turn(c, d, b) <= 0:
                raise ValueError(f"{name}: profile edges {i} and {j} intersect")
    return outline
