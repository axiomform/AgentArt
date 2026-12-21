"""Sunreach, a mountain watchtower. The beacon shines above the rail on all four sides."""

from math import cos, pi, sin, sqrt

from agentart.geometry import MeshBuilder
from agentart.materials import Surface
from agentart.model import Model


def matte(*colors):
    return tuple(Surface(rgb, 0, 0.2) for rgb in colors)


MORTAR, SLATE, ASH, STONE, CHALK = matte(
    (58, 62, 79), (105, 113, 132), (126, 136, 152), (148, 155, 164), (191, 185, 171))
TIMBER, OAK, CEDAR, HONEY, PLASTER = matte(
    (67, 36, 35), (108, 56, 38), (151, 76, 42), (196, 116, 61), (247, 212, 150))
TILES = matte((20, 72, 90), (18, 100, 115), (23, 121, 129), (47, 146, 143))
WINE, RED, SCARLET = matte((130, 23, 47), (201, 34, 47), (235, 57, 43))
IRON = Surface((56, 52, 66), 0.63, 0.43)
BRASS = Surface((226, 142, 51), 0.63, 0.50)
GOLD = Surface((255, 201, 78), 0.50, 0.56)
AMBER, FLAME = matte((255, 129, 24), (255, 215, 75))
SWATCHES = (MORTAR, SLATE, ASH, STONE, CHALK, TIMBER, OAK, CEDAR, HONEY, PLASTER,
            *TILES, WINE, RED, SCARLET, IRON, BRASS, GOLD, AMBER, FLAME)


def masonry(wall, face):
    # Half a block of offset on alternate courses, with a shared corner quoin.
    for row in range(8):
        y = 0.51 + 0.42 * row
        edges = [-1.44, -1.08, -0.36, 0.36, 1.08, 1.44] if row % 2 else [-1.44, -0.72, 0, 0.72, 1.44]
        for i, (a, b) in enumerate(zip(edges, edges[1:])):
            shade = (ASH, STONE, ASH, SLATE, STONE)[(row * 3 + i + face) % 5]
            wall.box(((a + b) / 2, y, 1.68), (b - a - 0.018, 0.402, 0.18), shade)
        wall.box((1.66, y, 1.66), (0.49, 0.407, 0.49), STONE if row % 2 else CHALK)
    if face:
        wall.box((0, 2.05, 1.78), (0.36, 1.16, 0.05), MORTAR)
        wall.box((0, 2.05, 1.81), (0.15, 0.86, 0.02), IRON)
        for y in (1.44, 2.66):
            wall.box((0, y, 1.81), (0.68, 0.16, 0.24), CHALK)


def gate(door):
    """Build the oak planks, voussoirs and straps relative to the sill."""
    def arc(i, r):
        a = pi * i / 9
        return cos(a) * r, 1.36 + sin(a) * r

    arch = [(-0.66, 0), (0.66, 0)] + [arc(i, 0.66) for i in range(10)]
    door.extrude(arch, 0.14, TIMBER)
    for i in range(6):
        x = (i - 2.5) * 0.21
        height = 1.36 + sqrt(0.65**2 - x**2)
        door.box((x, height / 2, 0.08), (0.20, height, 0.08), CEDAR if i % 2 else OAK)
    for i in range(9):
        r = 0.99 if i == 4 else 0.92
        block = (arc(i + 0.04, 0.65), arc(i + 0.04, r), arc(i + 0.96, r), arc(i + 0.96, 0.65))
        door.extrude(block, 0.39 if i == 4 else 0.32, CHALK if i % 2 == 0 else STONE)
    for side in door.mirrored():
        for row in range(4):
            side.box((0.79, 0.17 + 0.34 * row, 0), (0.28, 0.327, 0.33), CHALK if row % 2 else STONE)
    for y in (0.34, 1.35):
        door.box((0, y, 0.14), (1.27, 0.113, 0.065), IRON)
        for pin in door.local(origin=(-0.50, y, 0.175)).linear(5, (0.25, 0, 0)):
            pin.cylinder((0, 0, 0), (0, 0, 0.025), 0.03, BRASS)
    door.torus((0, 0.80, 0.19), 0.135, 0.029, BRASS, segments=12)
    door.box((0, 0.94, 0.175), (0.11, 0.13, 0.082), GOLD)


def steps(stair, height, count=6, run=0.36):
    rise = height / count
    for i in range(count):
        h = (count - i) * rise
        z = i * run + run / 2
        stair.box((0, h / 2, z), (2.04, h, run), SLATE)
        stair.box((0, h - 0.035, z), (2.13, 0.086, run + 0.034), STONE if i % 2 else CHALK)
    for side in stair.mirrored():
        for i in (0, count - 1):
            h = (count - i) * rise + 0.85
            z = run * (i + 0.5)
            side.box((0.96, h - 0.43, z), (0.19, 0.86, 0.19), OAK)
            side.box((0.96, h - 0.13, z), (0.22, 0.087, 0.22), IRON)
            side.box((0.96, h, z), (0.24, 0.08, 0.24), HONEY)
        side.beam((0.96, height + 0.66, run / 2), (0.96, rise + 0.66, run * (count - 0.5)),
                  0.14, 0.14, CEDAR)


def timber_wall(wall):
    """Half-timbered keeper's room, with brackets extending under the gallery."""
    wall.box((0, 0, 0.08), (1.05, 1.37, 0.13), TIMBER)
    for jamb in wall.mirrored():
        jamb.box((0.22, 0, 0.14), (0.33, 1.14, 0.04), AMBER)
        jamb.box((0.53, 0, 0.13), (0.13, 1.46, 0.15), OAK)
        jamb.beam((0.57, -0.75, 0.04), (1.52, 0.86, 0.04), 0.155, 0.14, OAK)
        jamb.beam((1.45, -0.69, 0.04), (2.02, 0.90, 0.62), 0.20, 0.22, CEDAR)
    wall.box((0, 0.12, 0.17), (1.08, 0.084, 0.09), TIMBER)
    wall.box((0, -0.72, 0.14), (1.44, 0.14, 0.34), CEDAR)
    wall.box((0, 0.75, 0.14), (1.32, 0.13, 0.22), CEDAR)
    wall.box((1.53, 0, -0.07), (0.24, 1.96, 0.24), TIMBER)


def standard(cloth):
    # The hanger holds the hem clear of the edge of the gallery.
    cloth.box((0, -0.035, -0.17), (0.79, 0.09, 0.30), OAK)
    cloth.cylinder((-0.51, 0, 0.04), (0.51, 0, 0.04), 0.05, BRASS)
    # Nested pennants follow the same pointed hem, leaving a fine gold border.
    for depth, width, length, fabric in ((0, 0.43, 1.70, WINE), (0.034, 0.39, 1.63, GOLD),
                                         (0.067, 0.35, 1.54, RED)):
        cloth.local(origin=(0, 0, depth)).extrude(
            [(-width, 0), (width, 0), (width, 0.29 - length), (0, -length), (-width, 0.29 - length)],
            0.036, fabric)
    crest = cloth.local(origin=(0, -0.77, 0.09))
    crest.extrude([(0, 0.46), (0.12, 0.10), (0.31, 0), (0.12, -0.10),
                   (0, -0.46), (-0.12, -0.10), (-0.31, 0), (-0.12, 0.10)], 0.042, GOLD)
    crest.cylinder((0, 0, 0.02), (0, 0, 0.05), 0.095, WINE)


def gallery(side, height):
    # Coordinates start at the centre of one side of the gallery floor.
    side.box((0, -0.19, 0), (4.39, 0.34, 0.28), TIMBER)
    side.box((0, -0.29, 0.14), (4.71, 0.068, 0.08), HONEY)
    side.box((2.08, height / 2, 0), (0.29, height + 0.06, 0.29), OAK)
    for y in (0.15, height - 0.1):
        side.box((2.08, y, 0), (0.41, 0.29, 0.41), CEDAR)
        side.box((2.08, y, 0), (0.43, 0.085, 0.43), BRASS)
    for bracket in side.mirrored():
        bracket.beam((1.99, height - 0.81, 0), (1.13, height, 0), 0.21, 0.19, CEDAR)
    for bar in side.local(origin=(-1.56, 0.44, 0)).linear(7, (0.52, 0, 0)):
        bar.box((0, 0, 0), (0.10, 0.86, 0.10), OAK)
    side.box((0, 0.14, 0), (4.12, 0.115, 0.14), CEDAR)
    side.box((0, 0.82, 0), (4.12, 0.16, 0.17), CEDAR)
    side.box((0, 0.92, 0), (4.12, 0.063, 0.23), HONEY)
    standard(side.local(origin=(-1.04, 0.87, 0.26)))


def beacon(lamp, suspension):
    lamp.stack([(-0.94, 0.10), (-0.82, 0.25), (-0.68, 0.25), (-0.54, 0.56),
                (-0.45, 0.56), (-0.34, 0.45), (-0.20, 0.58), (0.14, 0.58),
                (0.34, 0.45), (0.42, 0.62), (0.51, 0.62), (0.70, 0.24), (0.79, 0.15)],
               [BRASS, IRON, BRASS, GOLD, IRON, AMBER, FLAME, AMBER, BRASS, GOLD, IRON, BRASS], sides=8)
    for strut in lamp.radial(8, phase=0.5):
        strut.cylinder((0, -0.47, 0.57), (0, 0.43, 0.57), 0.042, IRON)
    lamp.cylinder((0, 0.75, 0), (0, suspension, 0), 0.075, IRON)
    lamp.mount("Beacon", position=(0, 0, 0))


# Each shingle course starts at a new radius, progressively steepening towards the vane.
ROOF = [(0, 2.94), (0.16, 2.46), (0.36, 2.04), (0.61, 1.69), (0.91, 1.38),
        (1.26, 1.10), (1.66, 0.84), (2.11, 0.62), (2.61, 0.39), (3.14, 0.18)]


def roof(top):
    def tile_edge(left, right, y, inner, outer):
        # Width is a fraction of the roof face, so even the corner tiles taper to fit.
        return [(left * inner, y, inner), (right * inner, y, inner),
                (right * outer, y, outer), (left * outer, y, outer)]

    top.box((0, -0.24, 0), (4.83, 0.28, 4.83), TIMBER)
    top.box((0, -0.13, 0), (5.63, 0.14, 5.63), CEDAR)
    top.box((0, -0.032, 0), (5.81, 0.081, 5.81), HONEY)
    top.stack([(y, sqrt(2) * r) for y, r in ROOF], sides=4, surface=TILES[0])
    for face, side in enumerate(top.radial(4)):
        for row, ((y, r), (h, end)) in enumerate(zip(ROOF, ROOF[1:])):
            count = max(2, round(r * 4.4))
            for i in range(count):
                a, b = (i + 0.018) * 2 / count - 1, (i + 0.982) * 2 / count - 1
                tile = TILES[(row + i * 3 + face) % len(TILES)]
                side.loft([tile_edge(a, b, y, r - 0.05, r + 0.085),
                           tile_edge(a, b, h, end - 0.04, end + 0.036)], surface=tile)
            side.beam((r + 0.04, y + 0.035, r + 0.04), (end + 0.04, h + 0.035, end + 0.04),
                      0.145, 0.16, BRASS, reference=(1, 0, -1))
    top.stack([(3, 0.24), (3.18, 0.30), (3.25, 0.30), (3.46, 0.082)], [IRON, GOLD, BRASS], sides=8)


def flag(pole):
    pole.cylinder((0, 0, 0), (0, 1.76, 0), 0.059, BRASS)
    pole.ellipsoid((0, 1.82, 0), (0.12, 0.18, 0.12), GOLD, segments=8, rings=5)

    def fold(x, y, z, lower, upper):
        return [(x, y + dy, z + dz) for dy, dz in
                [(lower, -0.02), (upper, -0.02), (upper, 0.02), (lower, 0.02)]]

    # The forked end trails downwind from the broad section at the hoist.
    pole.loft([fold(0, 1.05, 0, -0.50, 0.50), fold(0.53, 1.02, 0.14, -0.50, 0.50),
               fold(1.23, 1.14, 0.19, -0.41, 0.41), fold(1.75, 1.09, -0.04, -0.37, 0.37)],
              [RED, SCARLET, RED])
    for sign in (-1, 1):
        pole.loft([fold(1.75, 1.09, -0.04, 0, sign * 0.37),
                   fold(2.62, 0.93, -0.18, sign * 0.29, sign * 0.33)], surface=WINE)
    pole.box((0, 1.05, 0), (0.14, 1.08, 0.14), GOLD)


def build():
    mesh = MeshBuilder(SWATCHES)
    mesh.box((0, 0.15, 0), (4.1, 0.30, 4.1), ASH)
    mesh.box((0, 1.96, 0), (3.41, 3.42, 3.41), MORTAR)
    mesh.box((0, 3.78, 0), (3.94, 0.25, 3.94), CHALK)
    mesh.box((0, 3.98, 0), (3.65, 0.18, 3.65), OAK)
    mesh.box((0, 4.94, 0), (3.16, 1.86, 3.16), PLASTER)
    for i, side in enumerate(mesh.radial(4)):
        masonry(side, i)
        timber_wall(side.local(origin=(0, 4.94, 1.58)))
    sill = 1.08
    steps(mesh.local(origin=(0, 0, 1.78)), sill)
    gate(mesh.local(origin=(0, sill, 1.81)))

    deck = mesh.local(origin=(0, 6.1, 0))
    deck.box((0, -0.09, 0), (4.61, 0.18, 4.61), OAK)
    clearance = 3.08
    for side in deck.radial(4):
        gallery(side.local(origin=(0, 0, 2.08)), clearance)
    beacon(deck.local(origin=(0, clearance / 2, 0)), suspension=clearance / 2)
    top = deck.local(origin=(0, clearance + 0.36, 0))
    roof(top)
    flag(top.local(origin=(0, 3.39, 0), yaw=0.45))
    return Model.from_palette(mesh, size=(64, 512), emissive=(AMBER, FLAME), diffuse_scale=0.25)
