"""Stage outputs from one inspection and publish their report last."""

from contextlib import contextmanager
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .inspection import inspected_mesh
from .model import Model


@contextmanager
def staged_outputs(model: Model, directory: Path, *, name=None, write_report=True):
    directory = Path(directory).resolve()
    directory.mkdir(exist_ok=True, parents=True)
    with inspected_mesh(model) as (report, mesh), TemporaryDirectory(dir=directory) as temp:
        work = Path(temp)
        report.update(schema_version=2, name=name or directory.name, artifacts={})
        if not report["errors"]:
            yield report, mesh, work

        # Invalid recipes publish diagnostics only. Render/export exceptions
        # unwind the context before replacing any previous successful outputs.
        path = work / "Report.json"
        if write_report:
            path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        for file in work.iterdir():
            if file != path:
                file.replace(directory / file.name)
        if write_report:
            path.replace(directory / path.name)
        if report["errors"]:
            source = directory / path.name if write_report else report["name"]
            raise ValueError(f"Invalid model in {source}: {', '.join(report['errors'])}")
