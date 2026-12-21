"""Tidekeeper, a six-sided celestial lantern. Profiles use mm, AgentArt uses metres."""

from math import cos, sin, tau

from mathutils import Vector

from agentart.geometry import MeshBuilder
from agentart.materials import Surface
from agentart.model import Model
from agentart.profiles import regular_polygon, star

INK = Surface((14, 23, 49), 0.32, 0.39)
LAPIS = Surface((25, 53, 104), 0.27, 0.56)
AZURE = Surface((42, 86, 140), 0.31, 0.49)
BRONZE = Surface((116, 56, 31), 0.62, 0.39)
BRASS = Surface((211, 132, 50), 0.66, 0.48)
GOLD = Surface((249, 189, 88), 0.58, 0.46)
EDGE = Surface((255, 224, 151), 0.48, 0.42)
FRAME = (INK, LAPIS, AZURE, BRONZE, BRASS, GOLD, EDGE)

# A light change needs both the base and the emission atlas. Flip this flag
# to rebuild the other palette with exactly the same frame and mount poses.
WARM = False
TIDE = ((18, 40, 151), (17, 96, 216), (8, 169, 248), (41, 221, 255), (176, 255, 255))
EMBER = ((180, 38, 9), (246, 75, 8), (255, 142, 12), (255, 194, 45), (255, 247, 157))
LIGHT = EMBER if WARM else TIDE
JEWEL = tuple(Surface(rgb, 0.06, 0.66) for rgb in LIGHT)
HANDLE_Y = 307
HANDLE_RADIUS = 65

RIB = ((-.68, -1), (.68, -1), (1, -.36), (1, .45), (.57, 1), (-.57, 1), (-1, .45), (-1, -.36))


def fin(side, rows, surfaces):
    """Taper the rib in both tangential and radial directions."""
    side.loft_profile(RIB, [((u, y, r), (w, d)) for y, u, r, w, d in rows], surfaces)


def inlay(side, u, y, r, w, h, depth, rim, stone, slope=0):
    def outline(k, z):
        return side.ring((u + x*k*w, y + v*k*h, r + v*k*h*slope + z)
                         for x, v in [(0, 1), (1, 0), (0, -1), (-1, 0)])

    back, edge, lip = outline(.98, -depth), outline(1, .2), outline(.72, depth * .53)
    side.face(back, rim)
    side.bridge(back, edge, BRONZE)
    side.bridge(edge, lip, rim)
    side.fan(lip, side.vertex((u, y, r + depth)), [stone[i % len(stone)] for i in range(4)])


def chassis(mesh):
    # Flared roof and lower bell. Leave the middle open on all six faces.
    mesh.stack([(111, 128), (118, 158), (124, 158), (127, 166), (137, 166), (140, 172),
                 (144, 172), (148, 149), (154, 125), (181, 80), (207, 47), (213, 47), (218, 32)],
               [BRONZE, GOLD, BRONZE, INK, BRASS, GOLD, EDGE, BRASS, LAPIS, LAPIS, GOLD, BRASS])
    mesh.stack([(-213, 38), (-207, 48), (-199, 48), (-193, 57), (-161, 125), (-155, 151),
                 (-150, 161), (-143, 161), (-139, 157), (-126, 157), (-122, 161), (-117, 161),
                 (-112, 144), (-110, 123)],
               [BRASS, GOLD, BRONZE, LAPIS, BRASS, GOLD, BRASS, BRONZE, INK, BRASS, GOLD, EDGE, LAPIS])
    mesh.stack([(-111, 98), (-108, 98), (-106, 86), (-104, 66), (-102, 63), (-101, 57)],
               [GOLD, INK, LAPIS, JEWEL[2], INK], sides=12)
    mesh.stack([(103, 45), (105, 50), (108, 50), (110, 78), (113, 81)],
               [GOLD, JEWEL[1], BRONZE, INK], sides=12)

    for panel in mesh.radial(6, phase=.5):
        fin(panel, [(141, 0, 164, 7, 5), (155, 0, 125, 6, 4), (182, 0, 80, 4, 4),
                    (210, 0, 43, 3, 3)], [GOLD, BRASS, GOLD])
        fin(panel, [(-201, 0, 43, 5, 3), (-193, 0, 58, 5, 5), (-159, 0, 131, 7, 6)],
            [GOLD, BRASS])
        inlay(panel, 0, 132, 166, 7, 11, 4, GOLD, (JEWEL[2],))
        inlay(panel, 0, -132, 157, 7, 12, 4, GOLD, (JEWEL[2],))

    for i, panel in enumerate(mesh.radial(6)):
        inlay(panel, 0, 172, 84, 16, 15, 8, GOLD, (AZURE, INK, LAPIS, INK), -1.44)
        inlay(panel, 0, -175, 84, 14, 13, 8, GOLD, (AZURE, INK), 1.83)
        for sign in (-1, 1):
            inlay(panel, sign * 25, 164, 95, 3, 4, 4, BRASS, (GOLD,), -1.44)
            inlay(panel, sign * 36, -132, 136, 5, 4, 3, BRASS, (GOLD,))
        if i in (0, 3):
            inlay(panel, 0, 127, 145, 22, 26, 10, GOLD, (LAPIS, INK))
            inlay(panel, 0, 127, 155, 10, 16, 5, EDGE, JEWEL[1:])
            inlay(panel, 0, -132, 140, 25, 25, 11, GOLD, (LAPIS, INK))
            inlay(panel, 0, -132, 150, 11, 15, 6, EDGE, JEWEL[1:])
            continue
        # Four outboard struts leave the core visible in profile and three-quarter view.
        fin(panel, [(-142, 0, 134, 17, 9), (-114, 0, 136, 21, 13),
                    (-89, 0, 145, 16, 12), (-63, 0, 153, 9, 9), (6, 0, 157, 7, 7),
                    (69, 0, 152, 10, 10), (93, 0, 143, 18, 13), (116, 0, 137, 21, 13),
                    (138, 0, 136, 21, 10)], [BRASS, GOLD, BRASS, GOLD, BRASS, GOLD, BRASS, GOLD])
        fin(panel, [(-99, 0, 153, 4, 5), (-72, 0, 160, 8, 5), (5, 0, 164, 5, 4),
                    (78, 0, 159, 8, 5), (101, 0, 151, 5, 4)], [BRONZE, LAPIS, LAPIS, BRONZE])
        # Sweep the shoulders up to the cornice, leaving a pointed opening.
        for side in (-1, 1):
            fin(panel, [(51, 0, 152, 5, 5), (78, side * 15, 148, 5, 6),
                        (98, side * 32, 140, 6, 6), (109, side * 57, 130, 9, 6),
                        (119, side * 68, 121, 12, 7)], [BRASS, GOLD, GOLD, BRASS])
            fin(panel, [(-121, side * 51, 120, 12, 7), (-105, side * 40, 134, 8, 5),
                        (-96, side * 26, 142, 6, 6), (-66, 0, 152, 5, 5)], [BRASS, GOLD, BRASS])
        for sign in (-1, 1):
            inlay(panel, 0, sign * 105, 153, 14, 26, 7, GOLD, (INK, LAPIS))
            inlay(panel, 0, sign * 105, 159, 6, 14, 4, EDGE, JEWEL[1:])


def handle(mesh):
    mesh.stack([(210, 29), (219, 37), (226, 28), (240, 28), (249, 21), (255, 16)],
               [INK, GOLD, LAPIS, BRASS, GOLD], sides=12)
    mesh.torus((0, HANDLE_Y, 0), HANDLE_RADIUS, 8, GOLD)
    for sign in (-1, 1):
        x = sign * HANDLE_RADIUS
        mesh.sleeve((x, HANDLE_Y - 13, 0), (x, HANDLE_Y + 13, 0),
                    [(0, 8), (.17, 11), (.83, 11), (1, 8)], [GOLD, BRASS, EDGE])
    for panel in mesh.radial(2):
        inlay(panel, 0, 236, 28, 12, 15, 5, GOLD, (JEWEL[2], JEWEL[1]))
    # Leather wrap and pairs of engraved ferrules.
    angles = [-.84, -.81, -.71, -.67, -.63, -.58, -.45, -.30, -.15, 0,
              .15, .30, .45, .58, .63, .67, .71, .81, .84]
    rings, loop = [], regular_polygon(8)
    for a in angles:
        width = 10 if abs(a) <= .58 else (13 if abs(a) < .84 else 9)
        rings.append([(sin(a) * (HANDLE_RADIUS + width*v), HANDLE_Y + cos(a) * (HANDLE_RADIUS + width*v),
                       width*u) for u, v in loop])
    left = [BRASS, GOLD, BRONZE, GOLD, BRASS, LAPIS, INK, LAPIS, INK]
    mesh.loft(rings, left + left[::-1])
    mesh.stack([(-257, 1.5), (-233, 17), (-222, 10), (-220, 15), (-213, 18), (-208, 23)],
               [JEWEL[2], JEWEL[3], BRONZE, GOLD, BRASS])


def orbit(mesh):
    # Keep the slightly oblique axes of the original ecliptic.
    u = Vector((1, .42, 0)).normalized()
    v = Vector((.075, -.18, 1)).normalized()
    normal = u.cross(v).normalized()
    sections = []
    for i in range(48):
        a = i * tau / 48
        ray = u * cos(a) + v * sin(a)
        sections.append([ray * r + normal * h for r, h in ((86, -2), (90, -2), (90, 2), (86, 2))])
    mesh.loft(sections, surface=GOLD, closed=True)
    for side in (-1, 1):
        center = side * u * 88
        border = [center + Vector((x, y * 1.4, 0)) for x, y in star(4, 18, 6)]
        mesh.extrude([(p.x, p.y) for p in border], 6, GOLD)
        for front, sign in zip(mesh.radial(2), (1, -1)):
            inlay(front, center.x * sign, center.y, 3, 5, 8, 3, EDGE, (JEWEL[3],))


def crystal(mesh):
    rings = []
    for y, radius, phase in [(-23, 43, 0), (20, 51, .5)]:
        rings.append(mesh.ring((x * radius, y, z * radius) for x, z in regular_polygon(8, phase)))
    lo, hi = rings
    metres = mesh.local(unit="m")  # Keep the original rounding of the two tips.
    top, tip = metres.vertex((0, .084, 0)), metres.vertex((0, -.084, 0))
    for i in range(8):
        mesh.face((lo[i - 1], lo[i], tip), JEWEL[(1, 2, 0, 1, 2, 1, 0, 2)[i]])
        mesh.face((lo[i], hi[i - 1], hi[i]), JEWEL[(4, 3, 1, 3)[i % 4]])
        mesh.face((lo[i], lo[i - 1], hi[i - 1]), JEWEL[(2, 1, 4, 2)[i % 4]])
        mesh.face((hi[i - 1], hi[i], top), JEWEL[(3, 4, 1, 2)[i % 4]])

    # A few floating splinters echo the crystal without blocking its edges.
    for x, y, z, h in [(-63, 52, 9, 14), (-77, 37, 12, 5), (55, -59, -5, 11), (67, -48, -8, 4)]:
        top = mesh.vertex((x, y + h, z))
        tip = mesh.vertex((x, y - h, z))
        band = mesh.ring([(x + dx * h, y, z + dz * h) for dx, dz in
                          ((-.44, 0), (0, .36), (.44, 0), (0, -.36))])
        for i in range(4):
            mesh.face((band[i - 1], band[i], top), JEWEL[4 - i % 2])
            mesh.face((band[i], band[i - 1], tip), JEWEL[1 + i % 2])


def build():
    mesh = MeshBuilder(FRAME + JEWEL)
    mm = mesh.local(unit="mm")
    chassis(mm)
    handle(mm)
    orbit(mm)
    crystal(mm)
    mm.mount("Grip", position=(0, HANDLE_Y + HANDLE_RADIUS, 0))
    mm.mount("LightOrigin", position=(0, 0, 0))
    return Model.from_palette(mesh, size=(64, 384), emissive=JEWEL, diffuse_scale=.25)
