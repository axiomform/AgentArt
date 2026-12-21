"""Orthonormal local bases. Translation is stored in metres, independently of the drawing unit."""

from dataclasses import dataclass
from math import cos, hypot, sin

from mathutils import Matrix, Vector

from .profiles import number, point3


_UNITS = {"m": 1.0, "cm": .01, "mm": .001}
_IDENTITY = ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))


def _normalize(v, name):
    length = hypot(*v)
    if length == 0:
        raise ValueError(f"{name}: expected a nonzero direction")
    return tuple(x / length for x in v)


def _cross(a, b):
    x, y, z = a
    u, v, w = b
    return y*w-z*v, z*u-x*w, x*v-y*u


def _apply(basis, point):
    # Evaluate in Python precision until the final BMesh conversion. Small
    # changes in rounding can alter the chosen diagonal of a flat ngon.
    x, y, z = point
    return tuple(a*x + b*y + c*z for a, b, c in basis)


@dataclass(frozen=True)
class Transform:
    basis: tuple = _IDENTITY
    origin: tuple = (0., 0., 0.)
    unit: str = "m"
    reflected: bool = False

    @property
    def scale(self):
        return _UNITS[self.unit]

    def point(self, value):
        return Vector(_apply(self.basis, value)) * self.scale + Vector(self.origin)

    def direction(self, value):
        return Vector(_apply(self.basis, value))

    def pose(self, pose):
        # Keep forward and up under reflection. Recover the right axis so a
        # mount is a proper rotation and never passes a negative scale to GLB.
        m = Matrix(self.basis) @ pose.to_3x3()
        if self.reflected:
            m = m @ Matrix.Diagonal((-1., 1., 1.))
        result = m.to_4x4()
        result.translation = self.point(pose.translation)
        return result

    def _child(self, basis, origin, unit, mirror=False):
        if unit is None:
            unit = self.unit
        if unit not in _UNITS:
            raise ValueError(f"local unit: expected m, cm or mm, got {unit!r}")
        position = _apply(self.basis, point3(origin, "local origin"))
        offset = tuple(a + b * self.scale for a, b in zip(self.origin, position))
        columns = [_apply(self.basis, col) for col in zip(*basis)]
        return Transform(tuple(zip(*columns)), offset, unit, self.reflected != mirror)

    def local(self, origin, yaw, unit):
        angle = number(yaw, "local yaw")
        c, s = cos(angle), sin(angle)
        return self._child(((c, 0, s), (0, 1, 0), (-s, 0, c)), origin, unit)

    def oriented(self, normal, reference, origin):
        z = _normalize(point3(normal, "normal"), "normal")
        ref = _normalize(point3(reference, "reference"), "reference")
        perpendicular = _cross(z, ref)
        if hypot(*perpendicular) < 1e-8:
            raise ValueError("oriented: reference must not be parallel to normal")
        y = _normalize(perpendicular, "oriented")
        x = _cross(y, z)
        return self._child(tuple(zip(x, y, z)), origin, None)

    def mirror(self, axis):
        if axis not in ("X", "Y", "Z"):
            raise ValueError(f"mirrored axis: expected X, Y or Z, got {axis!r}")
        basis = tuple(tuple(-c for c in row) if k == axis else row for k, row in zip("XYZ", _IDENTITY))
        return self._child(basis, (0, 0, 0), None, mirror=True)
