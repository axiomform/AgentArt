"""Radial profiles, sweep orientation, seam twist and topology in Blender."""

from math import atan2, nan, pi

from mathutils import Vector
import numpy as np

from agentart.geometry import MeshBuilder
from agentart.inspection import inspect_model
from agentart.materials import palette
from agentart.model import Model
from agentart.profiles import rectangle
from agentart.rigging import Skeleton
from build import BRASS, IRON, SWATCHES


def sections(mesh, rows, sides, *, triangles=None, boundary=0):
    report = inspect_model(Model(mesh, *palette(SWATCHES, 32, 64)))
    assert not report["errors"] and bool(report["warnings"]) == bool(boundary), report
    geo = report["geometry"]
    assert geo["boundary_edges"] == geo["non_manifold_edges"] == boundary
    assert geo["triangles"] == (triangles or 2 * rows * sides) and not geo["degenerate_triangles"]
    points = np.array([tuple(v.co) for v in mesh.bm.verts])
    mesh.free()
    return points.reshape(rows, sides, 3)


origin = (0, 0, 0)
profile = [(1, -1), (2, -1), (2, 1), (1, 1)]
mesh = MeshBuilder(SWATCHES)
mesh.revolve(profile, BRASS, segments=8, phase=.5)
x, y, z = sections(mesh, 8, 4).transpose(2, 0, 1)
assert np.allclose(np.hypot(x, z), [1, 2, 2, 1]) and np.allclose(y, [-1, -1, 1, 1])
assert np.allclose(np.arctan2(x[0], z[0]), pi / 8)

rig = Skeleton()
rig.add("Root", None, Vector(origin), Vector((0, 1, 0)))
mesh = MeshBuilder(SWATCHES, rig)
mesh.local((1, 2, 3), unit="cm").torus((0, 0, 10), 50, 5, IRON, segments=12, sides=6, skin="Root")
tube = sections(mesh, 12, 6) - (1, 2, 3.1)
assert np.allclose(tube[0].mean(axis=0), (0, .5, 0), atol=1e-6)
assert np.allclose(np.hypot(np.linalg.norm(tube[:, :, :2], axis=2) - .5, tube[:, :, 2]), .05)

path = [origin, (3, 4, 0)]
outline = rectangle(2, 1)
mesh = MeshBuilder(SWATCHES)
mesh.sweep(path, outline, IRON, reference=(3, 4, 5), radius=.5, caps=False)
straight = sections(mesh, 2, 4, triangles=8, boundary=8)
assert np.allclose(straight.mean(axis=1), path)
assert np.allclose(straight[:, 1] - straight[:, 0], (0, 0, 1), atol=1e-6)
assert np.allclose(straight[:, 2] - straight[:, 1], (.4, -.3, 0), atol=1e-6)

# Recover the frames from the emitted rectangles. A nonplanar loop with unequal
# edge lengths should spread residual twist uniformly per metre, even at the seam.
bends = [origin, (3, 0, 0), (4, 2, 1), (2, 3, 4), (-1, 2, 1)]
for closed in (False, True):
    mesh = MeshBuilder(SWATCHES)
    mesh.sweep(iter(bends), outline, BRASS, radius=.2, closed=closed)
    rows = sections(mesh, 5, 4, triangles=40 if closed else 36)
    assert np.allclose(rows.mean(axis=1), bends, atol=1e-6)
    widths = [Vector(b - a).normalized() for a, b, c, d in rows]
    normals = [Vector(b - a).cross(Vector(d - a)).normalized() for a, b, c, d in rows]
    rates = []
    for i in range(0 if closed else 1, len(bends)):
        x = normals[i - 1].rotation_difference(normals[i]) @ widths[i - 1]
        angle = atan2(normals[i].dot(x.cross(widths[i])), x.dot(widths[i]))
        rates.append(angle / (Vector(bends[i]) - Vector(bends[i - 1])).length)
    assert np.allclose(rates, rates[0] if closed else 0, atol=1e-6), rates
    if closed:
        assert abs(rates[0]) > .001, rates

mesh = MeshBuilder(SWATCHES)
for draw in (
    lambda: mesh.revolve(rectangle(), BRASS),
    lambda: mesh.revolve(profile, BRASS, segments=2),
    lambda: mesh.revolve(profile, BRASS, phase=nan),
    lambda: mesh.torus(origin, 1, 1, IRON),
    lambda: mesh.torus(origin, 1, .1, IRON, sides=2),
    lambda: mesh.sweep(path, outline, BRASS, radius=0),
    lambda: mesh.sweep(path, outline, BRASS, reference=path[1]),
    lambda: mesh.sweep(path, outline, BRASS, closed=True),
    lambda: mesh.sweep(path + [origin], outline, BRASS),
    lambda: mesh.sweep(bends + [origin], outline, BRASS, closed=True),
    lambda: mesh.sweep(bends, outline, BRASS, closed=True, caps=True),
    lambda: mesh.sweep(path, [(0, 0), (1, 1), (0, 1), (1, 0)], IRON),
):
    try:
        draw()
        raise AssertionError(f"Invalid path accepted at line {draw.__code__.co_firstlineno}")
    except ValueError:
        assert not mesh.bm.verts
mesh.free()
print("Verified revolve, torus, open and closed sweeps, twist distribution and invalid inputs.")
