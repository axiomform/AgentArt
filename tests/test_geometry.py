"""Model-space invariants shared by frames, profiles, topology and palette shading."""

from math import pi, sqrt

from mathutils import Matrix, Vector
import numpy as np

from agentart.geometry import MeshBuilder, ellipse, section
from agentart.inspection import inspect_model
from agentart.materials import Surface, palette
from agentart.model import Model
from agentart.profiles import chamfered_rectangle, polygon, rectangle, regular_polygon, star
from agentart.rigging import Skeleton
from build import BRASS, IRON, SWATCHES


def close(actual, expected):
    np.testing.assert_allclose(actual, expected, atol=1e-6)


def rejects(builder, draw, clue):
    before = len(builder.bm.verts), len(builder.bm.faces), len(builder.mounts)
    try:
        draw()
    except ValueError as error:
        assert clue in str(error), error
    else:
        raise AssertionError(f"Invalid construction accepted at line {draw.__code__.co_firstlineno}")
    assert before == (len(builder.bm.verts), len(builder.bm.faces), len(builder.mounts))


mesh = MeshBuilder(SWATCHES)
mm = mesh.local((1, 2, 3), yaw=pi/2, unit="mm")
cm = mm.local((100, 0, 0), unit="cm")
close(cm.local((0, 0, 15)).point((0, 20, 0)), (1.15, 2.2, 2.9))
close(cm.direction((0, 0, 5)), (5, 0, 0))
tilt = mm.oriented((0, 2, 0), (0, 2, 3), origin=(0, 0, 300))
close(tilt.direction((1, 0, 0)), (1, 0, 0))
close(tilt.direction((0, 1, 0)), (0, 0, -1))
close(tilt.point((0, 0, 100)), (1.3, 2.1, 3))
close([frame.point((0, 0, 0)) for frame in cm.linear(3, (0, 0, 10))],
      [(1, 2, 2.9), (1.1, 2, 2.9), (1.2, 2, 2.9)])
close([frame.direction((0, 0, 1)) for frame in mesh.radial(2, phase=.5)], [(1, 0, 0), (-1, 0, 0)])
tilt.mount("Top", position=(0, 0, 100))
close(mesh.mounts["Top"].translation, (1.3, 2.1, 3))
for i, frame in enumerate(mm.mirrored("X")):
    frame.mount(str(i), Matrix.Translation((100, 0, 0)) @ Matrix.Rotation(pi/2, 4, "Y"))
    pose = mesh.mounts[str(i)]
    close(pose.translation, (1, 2, 3 + (2*i-1)*.1))
    close(pose.to_3x3().determinant(), 1)
    close(pose.to_3x3() @ Vector((0, 0, 1)), (0, 0, 2*i-1))
close(mm.mirrored("Y")[1].mirrored("Y")[1].point((0, 60, 0)), (1, 2.06, 3))
rejects(mesh, lambda: mm.mount("Top", position=(0, 0, 0)), "Duplicate")
rejects(mesh, lambda: mesh.local(unit="in"), "unit")
rejects(mesh, lambda: mm.oriented((0, 0, 0), (1, 2, 3)), "nonzero")
rejects(mesh, lambda: mm.oriented((0, 2, 0), (0, -1, 0)), "parallel")
rejects(mesh, lambda: mm.mirrored("W"), "axis")
rejects(mesh, lambda: mm.radial(0), "count")
rejects(mesh, lambda: mm.linear(1.5, (1, 2, 3)), "count")
mesh.free()

# Both implicit swatch coordinates and custom patches must follow the
# reflected vertices even though winding reverses on the construction mesh.
for patch in (False, True):
    mesh = MeshBuilder(SWATCHES)
    for frame in mesh.mirrored():
        verts = frame.ring([(1, 0, 0), (2, 0, 0), (1, 1, 0)])
        if patch:
            frame.patch(verts, [(0, 0), (.6, 0), (0, .4)])
        else:
            frame.face(verts, BRASS)
    mesh.bm.normal_update()
    a, b = mesh.bm.faces
    close(a.normal, (0, 0, 1))
    close(b.normal, a.normal)
    for p, q in zip(a.loops, reversed(list(b.loops)), strict=True):
        close(p[mesh.uv].uv, q[mesh.uv].uv)
        close(q.vert.co, (-p.vert.co.x, p.vert.co.y, 0))
    mesh.free()

rig = Skeleton()
rig.add("Root", None, Vector((0, 0, 0)), Vector((0, 1, 0)))
rig.add("Tip", "Root", Vector((0, 1, 0)), Vector((0, 2, 0)))
mesh = MeshBuilder(SWATCHES, rig)
for frame in mesh.local(unit="mm").mirrored("Z"):
    frame.box((0, 0, 500), (300, 200, 100), BRASS,
              skin=lambda p: {"Root": .25, "Tip": .75} if p.z > .4 else {"Root": 1})
for v in mesh.bm.verts:
    weights = dict(v[mesh.deform].items())
    assert weights == ({0: .25, 1: .75} if v.co.z > 0 else {0: 1})
rejects(mesh, lambda: mesh.stack([(0, 1), (1, 1)], surface=BRASS,
                                skin=lambda p: {"Root" if p.y == 0 else "Missing": 1}), "skin weights")
mesh.free()

hexagon = regular_polygon(6)
close(np.linalg.norm(hexagon, axis=1), np.ones(6))
close(np.ptp(hexagon, axis=0), (2, sqrt(3)))
close(np.ptp(ellipse(6), axis=0), (2, 2))
close(regular_polygon(6, phase=0)[0], (0, 1))
close(np.ptp(chamfered_rectangle(4, 6, 1), axis=0), (4, 6))
close(np.linalg.norm(star(5, 3, 1), axis=1), [3, 1]*5)
mesh = MeshBuilder(SWATCHES)
mesh.stack([(0, 1), (2, 1), (2, .8), (.2, .8)], [BRASS, IRON, BRASS])
report = inspect_model(Model.from_palette(mesh))
assert not report["warnings"] and not report["errors"], report
assert len(mesh.bm.verts) == 24 and len(mesh.bm.faces) == 20
mesh.free()

# A malformed final seam sample must fail before the loft inserts any vertices.
mesh = MeshBuilder(SWATCHES)
for bad, clue in (
    ((1, 2), "channels"), (((1, 2), (1,)), "channels"),
    (((1e50, 0), (0, 0)), "LocalUV"), (((0, float("nan")), (0, 1)), "LocalUV"),
    (((0, 0), (-.1, 0)), "Controls"), (((0, 0), (0, 1.1)), "Controls"),
    (((0, 0), (True, 0)), "Controls"), (((0, 0), (float("inf"), 1)), "Controls"),
):
    rejects(mesh, lambda: mesh.stack([(0, 2), (1, 1)], surface=BRASS,
                                     channels=lambda u, v: bad if u == v == 1 else ((u, v), (v, 0))), clue)
base = mesh.ring([(1, 0, 0), (0, 0, 1), (-1, 0, 0)])
rejects(mesh, lambda: mesh.face(base, BRASS, channels=[]), "3 corners")
rejects(mesh, lambda: mesh.patch(base, [(0, 0)] * 3, channels=[((1, 0), (1, 0))] * 4), "3 corners")
assert mesh.bm.loops.layers.uv.keys() == ["UVMap"]
mesh.face(base, BRASS, channels=[((i, -i), (i / 2, .25)) for i in range(3)])
top = mesh.ring([(1, 1, 0), (0, 1, 1), (-1, 1, 0)])
mesh.bridge(base, top, BRASS, channels=lambda u, v: ((u, v), (v, .75)))
mesh.face(top, IRON)
first, side, *_, last = mesh.bm.faces
local, controls = (mesh.bm.loops.layers.uv[name] for name in ("LocalUV", "Controls"))
close([loop[local].uv for loop in first.loops], [(0, 0), (1, -1), (2, -2)])
close([loop[controls].uv for loop in first.loops], [(0, .25), (.5, .25), (1, .25)])
close([loop[local].uv for loop in side.loops], [(2/3, 0), (1, 0), (1, 1), (2/3, 1)])
assert all(tuple(loop[layer].uv) == (0, 0) for loop in last.loops for layer in (local, controls))
mesh.free()

mesh = MeshBuilder(SWATCHES)
start = section((0, 0, 0), (1, 1), rectangle())
end = section((0, 1, 0), (1, 1), rectangle())
rejects(mesh, lambda: regular_polygon(2), "sides")
rejects(mesh, lambda: chamfered_rectangle(1, 2, .5), "chamfer")
rejects(mesh, lambda: star(4, 1, 2), "inner_radius")
rejects(mesh, lambda: polygon([(0, 0), (0, 0), (1, 1)]), "repeated")
rejects(mesh, lambda: mesh.loft_profile(hexagon, [((0, 0, 0), (1, 0))], surface=BRASS), "section 0")
rejects(mesh, lambda: mesh.stack([(0, 3), (1,)], surface=BRASS), "level 1")
rejects(mesh, lambda: mesh.sleeve((0, 0, 0), (1, 0, 0), [(0, 1), (1, 0)], surface=BRASS), "band 1")
rejects(mesh, lambda: mesh.loft([start, end[:-1]], surface=BRASS), "section 1")
rejects(mesh, lambda: mesh.loft([start, end], surfaces=SWATCHES), "expected 1")
rejects(mesh, lambda: mesh.loft([start, end], [IRON], surface=BRASS), "either")
rejects(mesh, lambda: mesh.loft([start, end], surface=BRASS, closed=True), "at least 3")
rejects(mesh, lambda: mesh.loft([start, end, start], surface=BRASS, closed=True), "repeats")
rejects(mesh, lambda: mesh.loft([start, end, start], surface=BRASS, closed=True, caps=True), "caps")
mesh.loft([start, end], surface=IRON, caps=False)
assert len(mesh.bm.faces) == 4 and sum(e.is_boundary for e in mesh.bm.edges) == 8
tip = mesh.vertex((0, 2, 0))
ring = list(mesh.bm.verts)[4:8]
rejects(mesh, lambda: mesh.fan(ring, ring[0], surface=BRASS), "apex")
rejects(mesh, lambda: mesh.fan(ring, tip, [IRON]), "expected 4")
mesh.fan(ring, tip, [IRON, BRASS]*2)
for i, face in enumerate(list(mesh.bm.faces)[4:]):
    assert len(face.verts) == 3
    close(np.mean([loop[mesh.uv].uv.y for loop in face.loops]), .25 if i % 2 else .75)
mesh.free()

# Discontiguous emission stripes, uneven height and RGB byte truncation.
light = Surface((71, 155, 233), .3, .7)
mesh = MeshBuilder((*SWATCHES, light))
base, packed = palette(mesh.swatches, 7, 10)
plain = Model.from_palette(mesh, size=(7, 10))
assert plain.emission is None and np.array_equal(plain.base_color, base)
lit = Model.from_palette(mesh, size=(7, 10), emissive=(BRASS, light), diffuse_scale=.25)
assert np.array_equal(lit.metallic_smoothness, packed) and np.all(lit.emission[:, :, 3] == 255)
for band in (slice(0, 3), slice(6, 10)):
    assert np.array_equal(lit.emission[band], base[band])
    assert np.array_equal(lit.base_color[band, :, :3], base[band, :, :3] // 4)
assert np.array_equal(lit.base_color[3:6], base[3:6]) and not lit.emission[3:6, :, :3].any()
rejects(mesh, lambda: Model.from_palette(mesh, size=(3, 2)), "height")
rejects(mesh, lambda: Model.from_palette(mesh, diffuse_scale=1.5), "diffuse_scale")
rejects(mesh, lambda: Model.from_palette(mesh, emissive=(light._replace(metallic=.2),)), "unknown")
mesh.free()
print("Verified frame composition, reflected poses, UVs and skin, profile topology and palette emission.")
