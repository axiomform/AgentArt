"""Armatures, bone-local attachments and weighted limb sections."""

from dataclasses import dataclass

from mathutils import Matrix, Vector

from .geometry import ellipse


SIDES = ((-1, ".L"), (1, ".R"))
UP = Vector((0, 1, 0))
FORWARD = Vector((0, 0, 1))


@dataclass(frozen=True)
class Bone:
    """Local +Y runs to the tip. The projected forward vector fixes roll."""

    parent: str | None
    head: Vector
    tail: Vector
    forward: Vector


class Skeleton:
    def __init__(self):
        self.bones: dict[str, Bone] = {}
        self.sockets: dict[str, tuple[str, Matrix]] = {}

    def add(self, name, parent, head, tail, forward=FORWARD):
        if name in self.bones or (parent is not None and parent not in self.bones):
            raise ValueError(f"Invalid bone hierarchy at {name} under {parent}")
        axis = tail - head
        if not axis.cross(forward).length_squared:
            raise ValueError(f"Cannot orient bone {name} from {head} to {tail} with forward {forward}")
        self.bones[name] = Bone(parent, head, tail, axis.cross(forward).cross(axis).normalized())

    def socket(self, name: str, parent: str, local: Matrix):
        """Attach a transform relative to the head of a bone."""
        if parent not in self.bones or name in self.sockets:
            raise ValueError(f"Invalid socket '{name}' under '{parent}'")
        self.sockets[name] = parent, local


def limb(mesh, upper, lower, above, radius, below, surfaces, sides=8):
    # The plates end on rigid rings. A single shared loop of dark lining
    # joins them across the bend without intersecting end caps.
    profile = ellipse(sides)
    a, b = mesh.skeleton.bones[upper], mesh.skeleton.bones[lower]

    def band(bone, t, r, skin):
        center = bone.head.lerp(bone.tail, t)
        across = (bone.tail - bone.head).normalized().cross(bone.forward)
        return mesh.ring([center + (across * x + bone.forward * z) * r for x, z in profile], skin)

    rings = [band(a, t, r, upper) for t, r in above]
    rings.append(band(a, 1, radius, {upper: 0.5, lower: 0.5}))
    rings.extend(band(b, t, r, lower) for t, r in below)
    mesh.solid(rings, surfaces)
