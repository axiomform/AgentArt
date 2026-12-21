"""Start a recipe in a clean Blender process with the local AgentArt API."""

from pathlib import Path
import runpy
import sys

import bpy


script, *arguments = sys.argv[sys.argv.index("--") + 1:]
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(script).parent)]
sys.argv = [script, *arguments]
bpy.ops.wm.read_factory_settings(use_empty=True)
runpy.run_path(script, run_name="__main__")
