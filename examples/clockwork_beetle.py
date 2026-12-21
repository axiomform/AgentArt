"""Verdigris, a palm-sized clockwork stag beetle. Dimensions in millimetres."""

from math import cos, sin, tau

from agentart.geometry import MeshBuilder
from agentart.materials import Surface
from agentart.model import Model


STEEL = Surface((29, 31, 44), .68, .38)
IRON = Surface((60, 62, 78), .74, .54)
COPPER = Surface((146, 69, 42), .68, .46)
BRASS = Surface((210, 127, 51), .69, .55)
GOLD = Surface((251, 194, 85), .63, .58)
EDGE = Surface((255, 222, 146), .53, .48)
PETROL = Surface((10, 51, 68), .38, .53)
JADE = Surface((12, 116, 119), .32, .61)
MINT = Surface((43, 180, 154), .30, .62)
GLOW = Surface((255, 85, 15), .07, .56)
HONEY = Surface((255, 192, 68), .07, .59)
SWATCHES = (STEEL, IRON, COPPER, BRASS, GOLD, EDGE, PETROL, JADE, MINT, GLOW, HONEY)


def gear(dial, radius, teeth):
    """A toothed gold wheel over a recessed dark bearing, normal to local Z."""
    def disc(z, top, r, surface):
        dial.cylinder((0, 0, z), (0, 0, top), r * radius, surface, sides=24)

    disc(-6.5, -.4, 1.05, COPPER)
    disc(-.5, 0, 1.01, STEEL)
    dial.torus((0, 0, 0), 1.04 * radius, .65, GOLD, segments=24, sides=5)
    outline = []
    for i in range(teeth):
        for offset, r in ((-.29, .76), (-.18, .94), (.18, .94), (.29, .76)):
            a = (i + offset) * tau / teeth
            outline.append((sin(a) * r * radius, cos(a) * r * radius))
    dial.local((0, 0, .55)).extrude(outline, 1.2, BRASS)
    disc(1, 1.25, .59, PETROL)
    hub = dial.oriented(normal=(0, 1, 0), reference=(1, 0, 0), origin=(0, 0, 1.35))
    for spoke in hub.radial(6):
        spoke.box((0, 0, .325 * radius), (1.65, 1, .65 * radius), GOLD)
    disc(1, 2, .30, GOLD)
    disc(2, 2.3, .21, COPPER)
    dial.ellipsoid((0, 0, 2.25), (.16 * radius, .16 * radius, 1.35), HONEY, segments=8, rings=4)


def wing(side):
    # Each folded wing is a half dome with a raised gold lip at its lower edge.
    shell = [(4, 16, 13), (0, 26, 20), (-13, 31, 24), (-30, 32, 25),
             (-44, 28, 22), (-54, 18, 17), (-59, 8, 10)]
    profile = [(0, -.2), (.68, -.25), (.95, -.12), (1, .18), (.87, .46),
               (.68, .74), (.4, .93), (.14, 1), (0, .92)]
    lip = [(.85, -.14), (.98, -.16), (1.04, .05), (.91, .06)]
    back = side.oriented(normal=(0, 1, 0), reference=(1, 0, 0), origin=(1, 28, 0))
    sections = [((0, -z, 0), (width, height)) for z, width, height in shell]
    back.loft_profile(profile, sections, [BRASS, JADE, JADE, JADE, JADE, BRASS])
    back.loft_profile(lip, sections, surface=GOLD)
    gear(side.oriented(normal=(1, 1, 0), reference=(0, 0, -1), origin=(23.8, 46.8, -23)), 13.5, 12)
    for z, w, h in shell[1:-1]:
        side.ellipsoid((1 + .35 * w, 28 + .95 * h, z), (1.45, 1.5, 1.45), GOLD, segments=6, rings=4)


def key(body):
    stem = body.local((0, 0, -17), yaw=-.32)
    stem.stack([(48, 9), (53, 9), (54, 7), (55, 7), (56, 3), (65, 3), (68, 5)],
               [COPPER, GOLD, PETROL, GOLD, BRASS, GOLD], sides=12)
    for side in stem.mirrored():
        side.torus((9, 72, 0), 8.6, 2.65, GOLD, segments=20, sides=6)
    stem.box((0, 68, 0), (8, 8, 5), BRASS)
    stem.cylinder((0, 68, -3), (0, 68, 3), 3, EDGE)
    stem.cylinder((0, 68, -3.4), (0, 68, 3.4), 2, JADE)
    stem.mount("Winder", position=(0, 68, 0))


def face(side):
    eye = side.oriented(normal=(.63, .18, 1), reference=(1, 0, 0), origin=(11.8, 30, 44))
    eye.cylinder((0, 0, -5), (0, 0, 0), 7.2, COPPER, sides=12)
    eye.torus((0, 0, 0), 6.4, 1.15, GOLD, segments=16, sides=6)
    eye.ellipsoid((0, 0, .4), (5.6, 5.6, 4.2), GLOW, rings=6)
    eye.ellipsoid((-1.4, 1.8, 4), (1.6, 1.6, .75), HONEY, segments=8, rings=4)

    jaw = side.oriented(normal=(0, -1, -.13), reference=(1, 0, 0), origin=(0, 19.5, 39))
    jaw.extrude([(5, -3), (12, -2), (19, 9), (21, 19), (15, 28), (5, 35), (11, 24),
                 (13, 19), (5, 21), (12, 14), (9, 10), (4, 9), (7, 6)], 5, BRASS)
    jaw.local((0, 0, -2.8)).extrude([(7, 0), (11, 0), (17, 10), (19, 18), (12, 10)], 1, GOLD)
    side.cylinder((11, 36, 36), (24, 50, 46), 1.3, BRASS)
    side.ellipsoid((24, 50, 46), (2.4, 2.4, 2.4), GOLD, segments=8, rings=4)
    side.sleeve((24, 50, 46), (40, 56, 62), [(0, 1.3), (.6, 1), (.74, 2.5), (.98, 3), (1, 2)],
                [STEEL, GOLD, JADE, BRASS])
    side.ellipsoid((40, 56, 62), (2.4, 2.4, 2.4), HONEY, segments=8, rings=4)


def leg(side, hip_z, knee, foot):
    """Three sprung links with a brass pin through the knee and a flat sole."""
    hip = (14, 23, hip_z)
    u, v = foot
    ankle = (u, 5, v)
    toe = 1 if v > 0 else -1
    side.sleeve(hip, knee, [(0, 4), (.24, 4), (.34, 5.6), (.74, 5), (.8, 4.6), (1, 3.1)],
                [STEEL, GOLD, PETROL, BRASS, IRON])
    side.sleeve(knee, ankle, [(0, 3.2), (.18, 4.8), (.24, 4.6), (.72, 3), (.78, 3), (1, 1.75)],
                [IRON, GOLD, JADE, BRASS, STEEL])
    side.ellipsoid(knee, (5.2, 5.2, 5.2), COPPER, segments=10, rings=6)
    cap = side.oriented(normal=(1, .3, .8 * toe), reference=(0, 1, 0), origin=knee)
    cap.cylinder((0, 0, 2), (0, 0, 5.6), 3.9, GOLD, sides=10)
    cap.cylinder((0, 0, 5.6), (0, 0, 6.1), 2, STEEL)
    side.local((u, 0, v)).stack([(0, 2.7), (2, 3.2), (4, 3.2), (6, 2.1)], [STEEL, GOLD, BRASS])
    side.cone((u, 2.5, v), (u + 4, .2, v + 7 * toe), 2.35, STEEL)


def build():
    mesh = MeshBuilder(SWATCHES)
    body = mesh.local(unit="mm")
    # Abdomen, thorax and the smaller masked head face +Z.
    body.ellipsoid((0, 24, -25), (29, 15, 35), IRON, segments=16)
    body.ellipsoid((0, 28, 12), (26, 17, 17), PETROL, segments=16)
    body.local((0, 0, 13)).stack([(35, 15), (39, 15), (44, 11), (45, 8), (48, 4)],
                                [BRASS, JADE, GOLD, MINT], sides=12)
    body.ellipsoid((0, 29, 35), (18, 13, 14), JADE)
    for side in body.mirrored():
        wing(side)
        face(side)
        leg(side, 20, (38, 32, 28), (46, 45))
        leg(side, 5, (46, 30, 1), (57, -4))
        leg(side, -9, (42, 29, -29), (50, -49))
    key(body)
    gear(body.local((0, 28, -59), yaw=tau / 2), 9, 10)
    return Model.from_palette(mesh, size=(64, 352), emissive=(GLOW, HONEY), diffuse_scale=.25)
