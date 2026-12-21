"""Load a trusted Python recipe in the launcher's pinned engine environment."""

from contextlib import contextmanager
from pathlib import Path
import runpy
import sys

from .model import Model


@contextmanager
def load_recipe(path: Path, *, entry="build", import_root=None):
    """Build once and own the construction mesh until the command finishes."""
    path = Path(path).resolve()
    if not path.is_file() or not entry.isidentifier():
        raise ValueError(f"Expected a recipe file and function name, got '{path}:{entry}'")
    roots = [str(path.parent)]
    if import_root is not None:
        root = Path(import_root).resolve()
        if not root.is_dir():
            raise ValueError(f"Expected an import directory, got '{root}'")
        roots.append(str(root))

    previous = sys.path, sys.argv, sys.dont_write_bytecode
    try:
        # Keep the engine ahead of recipe and host imports, even if the
        # project pins its own copy. Never run the recipe's main program.
        sys.path = [sys.path[0], *roots, *sys.path[1:]]
        sys.argv = [str(path)]
        sys.dont_write_bytecode = True
        build = runpy.run_path(str(path)).get(entry)
        if not callable(build):
            raise ValueError(f"Missing callable '{entry}' in '{path}'")
        model = build()
        if not isinstance(model, Model):
            raise TypeError(f"Expected a Model from '{path}:{entry}', got {type(model).__name__}")
        try:
            yield model
        finally:
            model.mesh.free()
    finally:
        sys.path, sys.argv, sys.dont_write_bytecode = previous
