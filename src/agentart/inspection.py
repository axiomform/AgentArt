"""Report recipe-space geometry and skinning, then inspect the triangles used for preview."""

from contextlib import contextmanager
from hashlib import sha256
from math import isclose, isfinite

import numpy as np

from .channels import inspect_channels
from .geometry import _triangulate
from .model import Model


def _rig(builder, errors):
    def transform(name, value):
        matrix = np.asarray(value)
        if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
            errors.append(f"Invalid attachment matrix for '{name}'")
            return None
        return matrix.tolist()

    mounts = {name: transform(name, pose) for name, pose in builder.mounts.items()}
    parents, sockets = {}, {}
    unweighted = invalid = 0
    rig = builder.skeleton
    if rig is not None:
        for name, bone in rig.bones.items():
            if bone.parent is not None and bone.parent not in parents:
                errors.append(f"Invalid parent '{bone.parent}' for bone '{name}'")
            if not np.isfinite([bone.head, bone.tail, bone.forward]).all() or bone.head == bone.tail:
                errors.append(f"Invalid bone geometry for '{name}'")
            parents[name] = bone.parent
        if builder.groups != {name: i for i, name in enumerate(parents)}:
            errors.append("Skeleton changed after the mesh was created")
        for name, (parent, pose) in rig.sockets.items():
            if parent not in parents:
                errors.append(f"Invalid bone '{parent}' for socket '{name}'")
            sockets[name] = {"parent": parent, "matrix": transform(name, pose)}
        for vertex in builder.bm.verts:
            weights = vertex[builder.deform]
            if not weights:
                unweighted += 1
            elif (len(weights) > 4 or not isclose(sum(weights.values()), 1, abs_tol=1e-6)
                  or any(i < 0 or i >= len(parents) or w <= 0 for i, w in weights.items())):
                invalid += 1
        if unweighted or invalid:
            errors.append(f"Skinning has {unweighted} unweighted vertices and {invalid} invalid weight sets")
    return dict(bones=len(parents), parents=parents, mounts=mounts, sockets=sockets,
                unweighted_vertices=unweighted, invalid_weights=invalid)


def _uv(mesh, errors, warnings):
    layer = mesh.loops.layers.uv.get("UVMap")
    invalid = outside = 0
    if layer is None:
        errors.append("Missing UVMap")
    else:
        for face in mesh.faces:
            for loop in face.loops:
                u, v = loop[layer].uv
                if not (isfinite(u) and isfinite(v)):
                    invalid += 1
                elif not (0 <= u <= 1 and 0 <= v <= 1):
                    outside += 1
        if invalid:
            errors.append(f"{invalid} non-finite UV coordinates")
        if outside:
            warnings.append(f"{outside} UV coordinates outside the atlas")
    return dict(present=layer is not None, non_finite=invalid, outside=outside)


@contextmanager
def inspected_mesh(model: Model):
    """Borrow a triangulated Blender-space copy for the duration of a preview."""
    builder = model.mesh
    original = builder.bm
    errors, warnings = [], []
    geometry = dict(vertices=len(original.verts), edges=len(original.edges), faces=len(original.faces),
                    boundary_edges=sum(e.is_boundary for e in original.edges),
                    non_manifold_edges=sum(not e.is_manifold for e in original.edges),
                    loose_vertices=sum(not v.link_faces for v in original.verts))
    if geometry["non_manifold_edges"]:
        warnings.append(f"{geometry['non_manifold_edges']} non-manifold edges including "
                        f"{geometry['boundary_edges']} boundary edges")
    if geometry["loose_vertices"]:
        warnings.append(f"{geometry['loose_vertices']} vertices unused by faces")

    textures = {}
    try:
        for name, pixels in model.texture_maps().items():
            h, w, _ = pixels.shape
            textures[name] = dict(width=w, height=h, sha256=sha256(np.ascontiguousarray(pixels)).hexdigest())
    except ValueError as exc:
        errors.append(str(exc))
    materials = dict(swatches=len(builder.swatches), textures=textures, emission=model.emission is not None,
                     variants=list(model.variants))
    report = dict(geometry=geometry, materials=materials, uv=_uv(original, errors, warnings),
                  channels=inspect_channels(builder, errors),
                  rigging=_rig(builder, errors), errors=errors, warnings=warnings)
    points = np.array([tuple(v.co) for v in original.verts])
    if not original.faces:
        errors.append("The mesh has no faces")
    elif not np.isfinite(points).all():
        errors.append("Non-finite vertex coordinates")
    else:
        low, high = points.min(axis=0), points.max(axis=0)
        report["bounds"] = dict(min=low.tolist(), max=high.tolist(), center=((low + high) / 2).tolist())
        report["dimensions"] = dict(zip(("width", "height", "depth"), (high - low).tolist()))
    if "bounds" not in report:
        yield report, None
        return

    mesh = original.copy()
    try:
        _triangulate(mesh)
        geometry["triangles"] = len(mesh.faces)
        degenerate = geometry["degenerate_triangles"] = sum(f.calc_area() == 0 for f in mesh.faces)
        if degenerate:
            warnings.append(f"{degenerate} zero-area triangles")
        if degenerate == len(mesh.faces):
            errors.append("The mesh has no triangles with positive area")
        yield report, mesh
    finally:
        mesh.free()


def inspect_model(model: Model) -> dict:
    """Return JSON-compatible diagnostics in metres. The caller retains the model."""
    with inspected_mesh(model) as (report, _):
        return report
