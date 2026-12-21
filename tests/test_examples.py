"""Build each shipped recipe and verify its attachments and embedded GLB data."""

from hashlib import sha256
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Matrix
import numpy as np

from agentart.glb import export_glb
from agentart.recipe import load_recipe
from test_glb import check_round_trip


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
LANTERN_MOUNTS = {"Grip": Matrix.Translation((0, .372, 0)), "LightOrigin": Matrix.Identity(4)}
# Original lantern (54c409c), construction mesh and raw RGBA8 atlases.
LANTERN_MESH = "fdb04e33a92b9ee0597aff4bbeac5a5ca96cff58d178245f450ddafce9731402"
TIDE = "78db0006843d7678179b4d25fd2d327350c3911e9cb93145e7335be9155acb6d"
EMBER = "677095915b116ceba048acd6aa70ed1e6d6813c26d08c3f733f47c76cf00a8f6"


def mesh_digest(mesh):
    """Capture float32 positions, face order, vertex indices and per-corner UVs."""
    mesh.bm.verts.index_update()
    digest = sha256()
    for v in mesh.bm.verts:
        digest.update(pack("<3f", *v.co))
    for face in mesh.bm.faces:
        digest.update(pack("<I", len(face.loops)))
        for loop in face.loops:
            digest.update(pack("<I2f", loop.vert.index, *loop[mesh.uv].uv))
    return digest.hexdigest()


def verify(recipe, output, mounts, *, atlas_digest=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path = output / (recipe.stem + ".glb")
    with load_recipe(recipe) as model:
        report = export_glb(path, model)
        assert not report["errors"] and not report["warnings"], (recipe, report)
        assert report["export"]["embedded_textures"] == 3
        assert report["geometry"]["triangles"] == report["export"]["triangles"] > 0
        actual = report["rigging"]["mounts"]
        assert actual.keys() == mounts.keys(), (recipe, actual)
        for name, pose in mounts.items():
            np.testing.assert_allclose(actual[name], pose, atol=1e-6, err_msg=f"{recipe}:{name}")
        check_round_trip(path, model)
        if atlas_digest:
            assert report["geometry"]["triangles"] == 6508
            assert mesh_digest(model.mesh) == LANTERN_MESH, recipe
            maps = model.base_color, model.metallic_smoothness, model.emission
            assert sha256(b"".join(p.tobytes() for p in maps)).hexdigest() == atlas_digest, recipe


def check(output):
    output.mkdir(parents=True, exist_ok=True)
    lantern = EXAMPLES / "arcane_lantern.py"
    verify(lantern, output, LANTERN_MOUNTS, atlas_digest=TIDE)
    # Exercise the documented palette switch without changing the working tree.
    with TemporaryDirectory() as temp:
        warm = Path(temp) / "arcane_lantern_warm.py"
        source = lantern.read_text(encoding="utf-8")
        assert source.count("WARM = False") == 1
        warm.write_text(source.replace("WARM = False", "WARM = True"), encoding="utf-8")
        verify(warm, output, LANTERN_MOUNTS, atlas_digest=EMBER)

    verify(EXAMPLES / "watchtower.py", output, {"Beacon": Matrix.Translation((0, 7.64, 0))})
    winder = Matrix.Translation((0, .068, -.017)) @ Matrix.Rotation(-.32, 4, "Y")
    verify(EXAMPLES / "clockwork_beetle.py", output, {"Winder": winder})
    print("Verified both lantern palettes, watchtower and clockwork beetle GLB round trips.")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
