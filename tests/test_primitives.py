"""Primitive envelopes, single poles, concave caps, beam roll and local skinning."""

from math import inf, nan, pi

from mathutils import Vector
import numpy as np

from agentart.geometry import MeshBuilder
from agentart.inspection import inspected_mesh
from agentart.materials import palette
from agentart.model import Model
from agentart.rigging import Skeleton
from build import BRASS, IRON, SWATCHES


ORIGIN = (0, 0, 0)
UP = (0, 1, 0)
OUTLINE = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)]


def check(builder, vertices, volume=None):
    model = Model(builder, *palette(SWATCHES, 32, 64))
    with inspected_mesh(model) as (report, tri):
        assert not report["errors"] and not report["warnings"], report
        assert report["geometry"]["vertices"] == vertices
        assert report["geometry"]["triangles"] == 2 * vertices - 4
        if volume is not None:
            assert np.isclose(tri.calc_volume(), volume), tri.calc_volume()
    coords = np.array([tuple(v.co) for v in builder.bm.verts])
    builder.free()
    return coords


mesh = MeshBuilder(SWATCHES)
mesh.box((3, 4, 5), (2, 4, 6), BRASS)
box = check(mesh, 8, 48)
assert np.allclose(box.min(axis=0), (2, 2, 2)) and np.allclose(box.max(axis=0), (4, 6, 8))

# The L-shaped cap excludes the notch, in both windings.
for outline in (OUTLINE, OUTLINE[::-1]):
    mesh = MeshBuilder(SWATCHES)
    mesh.extrude(iter(outline), 0.5, IRON)
    solid = check(mesh, 12, 1.5)
    assert set(solid[:, 2]) == {-0.25, 0.25}

mesh = MeshBuilder(SWATCHES)
mesh.cylinder(UP, ORIGIN, 2, IRON, sides=6)
cylinder = check(mesh, 12)
assert np.allclose(np.linalg.norm(cylinder[:, [0, 2]], axis=1), 2)
assert np.allclose(cylinder[:, 1], [1] * 6 + [0] * 6, atol=1e-6)

for radius in (0, 0.3):
    mesh = MeshBuilder(SWATCHES)
    mesh.cone(ORIGIN, (0, 3, 4), 1, BRASS, top_radius=radius, sides=7)
    cone = check(mesh, 14 if radius else 8)
    distance = cone @ np.array((0, 0.6, 0.8))
    assert np.allclose(distance[:7], 0, atol=1e-6) and np.allclose(distance[7:], 5)
    assert np.allclose(np.linalg.norm(cone[:7], axis=1), 1)
    assert np.allclose(np.linalg.norm(cone[7:] - (0, 3, 4), axis=1), radius)

for rings in (2, 4):
    mesh = MeshBuilder(SWATCHES)
    mesh.ellipsoid((1, 2, 3), (2, 3, 4), BRASS, segments=8, rings=rings)
    ellipsoid = check(mesh, 8 * (rings - 1) + 2)
    assert np.allclose(np.ptp(ellipsoid, axis=0), (4, 6, 8))
    assert np.allclose(np.linalg.norm((ellipsoid - (1, 2, 3)) / (2, 3, 4), axis=1), 1)
    assert np.count_nonzero(ellipsoid[:, 1] == -1) == np.count_nonzero(ellipsoid[:, 1] == 5) == 1

mesh = MeshBuilder(SWATCHES)
mesh.beam(ORIGIN, (3, 4, 0), 2, 1, IRON, reference=(3, 4, 5))
beam = check(mesh, 8, 10)
assert np.allclose(np.ptp(beam @ np.array((0.6, 0.8, 0))), 5)
assert np.allclose(np.ptp(beam @ np.array((0.8, -0.6, 0))), 1)
assert np.allclose(abs(beam[:, 2]), 1)

rig = Skeleton()
rig.add("Root", None, Vector(ORIGIN), Vector(UP))
mesh = MeshBuilder(SWATCHES, rig)
frame = mesh.local((1, 0, 0), yaw=pi / 2, unit="mm")
frame.beam(ORIGIN, (500, 0, 0), 100, 60, BRASS, skin="Root")
beam = check(mesh, 8, 0.003)
assert np.allclose(beam.mean(axis=0), (1, 0, -0.25))
assert np.allclose(np.ptp(beam, axis=0), (0.1, 0.06, 0.5))

mesh = MeshBuilder([BRASS])
for draw in (
    lambda: mesh.box((0, nan, 0), (1, 1, 1), BRASS),
    lambda: mesh.box(ORIGIN, (1, -2, 1), BRASS),
    lambda: mesh.cylinder(ORIGIN, UP, 1, BRASS, sides=2),
    lambda: mesh.cylinder(ORIGIN, ORIGIN, 1, BRASS),
    lambda: mesh.cone(ORIGIN, UP, 1, BRASS, top_radius=-1),
    lambda: mesh.cone(ORIGIN, UP, 1, BRASS, top_radius=nan),
    lambda: mesh.cone(ORIGIN, UP, 1, IRON),
    lambda: mesh.ellipsoid(ORIGIN, (1, inf, 1), BRASS),
    lambda: mesh.ellipsoid(ORIGIN, (1, 1, 1), BRASS, rings=1),
    lambda: mesh.ellipsoid(ORIGIN, (1, 1, 1), BRASS, segments=2),
    lambda: mesh.beam(ORIGIN, UP, 0, 1, BRASS),
    lambda: mesh.beam(ORIGIN, UP, 1, 1, BRASS, reference=UP),
    lambda: mesh.extrude(OUTLINE, 0, BRASS),
    lambda: mesh.extrude([(0, 0), (1, 0)], 1, BRASS),
    lambda: mesh.extrude([(0, 0), (1, 0), (2, 0)], 1, BRASS),
    lambda: mesh.extrude([(0, 0), (1, nan), (2, 1)], 1, BRASS),
    lambda: mesh.extrude([(0, 0), (1, 1), (0, 1), (1, 0)], 1, BRASS),
    lambda: mesh.extrude([(0, 0), (2, 0), (1, 0), (1, 1)], 1, BRASS),
    lambda: mesh.extrude([(0, 0), (2, 0), (2, 1), (1, 0), (0, 1)], 1, BRASS),
    lambda: mesh.extrude(OUTLINE + [OUTLINE[0]], 1, BRASS),
):
    try:
        draw()
        raise AssertionError(f"Invalid primitive accepted at line {draw.__code__.co_firstlineno}")
    except ValueError:
        assert not mesh.bm.verts
mesh.free()
print("Verified six primitive families, cap topology, beam orientation, local skinning and invalid inputs.")
