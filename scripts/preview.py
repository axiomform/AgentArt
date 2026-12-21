"""Load a trusted recipe as a module and preview one model without invoking its main program."""

import argparse
from pathlib import Path
import runpy
import sys

from agentart.model import Model
from agentart.rendering import LAYOUTS, render_preview


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("recipe", type=Path)
    parser.add_argument("--entry", default="build")
    parser.add_argument("--import-root", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--layout", choices=LAYOUTS, default="standard")
    parser.add_argument("--size", type=int, default=512)
    parser.add_argument("--frame-from", type=Path)
    material = parser.add_mutually_exclusive_group()
    material.add_argument("--variant")
    material.add_argument("--clay", action="store_true")
    args = parser.parse_args()
    recipe = args.recipe.resolve()
    if not recipe.is_file() or not args.entry.isidentifier():
        parser.error(f"Expected a recipe file and function name, got '{recipe}:{args.entry}'")
    if args.import_root and not args.import_root.is_dir():
        parser.error(f"Expected an import directory, got '{args.import_root}'")

    # Keep the launcher's engine first, even if a host pins a different version.
    sys.dont_write_bytecode = True
    sys.path.insert(1, str(recipe.parent))
    if args.import_root:
        sys.path.insert(2, str(args.import_root))
    sys.argv = [str(recipe)]
    build = runpy.run_path(str(recipe)).get(args.entry)
    if not callable(build):
        raise ValueError(f"Missing callable '{args.entry}' in '{recipe}'")
    model = build()
    if not isinstance(model, Model):
        raise TypeError(f"Expected a Model from '{recipe}:{args.entry}', got {type(model).__name__}")
    name = recipe.stem if args.entry == "build" else f"{recipe.stem}-{args.entry}"
    output = args.output or Path(__file__).resolve().parents[1] / "Build" / "Preview" / name
    try:
        report = render_preview(model, output, name=name, size=args.size, layout=args.layout,
                                variant=args.variant, clay=args.clay, frame_from=args.frame_from)
    finally:
        model.mesh.free()
    for warning in report["warnings"]:
        print(f"Warning: {warning}")
    print(f"{name}: {report['geometry']['triangles']} triangles, {report['rigging']['bones']} bones")
    print(output / "Preview.png")
    print(output / "Report.json")


if __name__ == "__main__":
    main()
