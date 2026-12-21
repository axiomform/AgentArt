"""Inspect, export or preview one Python recipe in background Blender."""

import argparse
import json
from pathlib import Path

from agentart.artifacts import staged_outputs
from agentart.glb import write_glb
from agentart.recipe import load_recipe
from agentart.rendering import LAYOUTS, render_preview


def main(argv=None):
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("recipe", type=Path)
    common.add_argument("--entry", default="build")
    common.add_argument("--import-root", type=Path)
    common.add_argument("--output", type=Path)
    commands.add_parser("inspect", parents=[common])
    export = commands.add_parser("export", parents=[common])
    export.add_argument("--format", choices=["glb"], default="glb")
    export.add_argument("--variant")
    preview = commands.add_parser("preview", parents=[common])
    preview.add_argument("--layout", choices=LAYOUTS, default="standard")
    preview.add_argument("--size", type=int, default=512)
    preview.add_argument("--frame-from", type=Path)
    preview.add_argument("--glb", action="store_true")
    preview.add_argument("--progress", type=Path, help=argparse.SUPPRESS)
    material = preview.add_mutually_exclusive_group()
    material.add_argument("--variant")
    material.add_argument("--clay", action="store_true")
    args = parser.parse_args(argv)

    # Keep stage information even if Blender exits before producing a report.
    stage = "recipe"

    def progress(value, error=None):
        nonlocal stage
        stage = value
        if args.command == "preview" and args.progress:
            args.progress.write_text(json.dumps(dict(stage=stage, error=error)), encoding="utf-8")

    progress(stage)
    try:
        run(args, progress)
    except Exception as exc:
        progress(stage, f"{type(exc).__name__}: {exc}")
        raise


def run(args, progress):
    name = args.recipe.stem if args.entry == "build" else f"{args.recipe.stem}-{args.entry}"
    output = args.output or Path(__file__).resolve().parents[1] / "Build" / args.command.title() / name
    with load_recipe(args.recipe, entry=args.entry, import_root=args.import_root) as model:
        if args.command == "preview":
            report = render_preview(model, output, name=name, size=args.size, layout=args.layout, glb=args.glb,
                                    variant=args.variant, clay=args.clay, frame_from=args.frame_from,
                                    _progress=progress)
        else:
            with staged_outputs(model, output, name=name) as (report, mesh, work):
                if args.command == "export":
                    write_glb(work / "Model.glb", model, mesh, report, variant=args.variant)

    for warning in report["warnings"]:
        print(f"Warning: {warning}")
    print(f"{name}: {report['geometry']['triangles']} triangles, {report['rigging']['bones']} bones")
    for file in report["artifacts"].values():
        print(output / file)
    print(output / "Report.json")


if __name__ == "__main__":
    main()
