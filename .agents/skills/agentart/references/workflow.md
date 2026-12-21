# Projects and one-off recipes

For a single review, use the project's pinned command and Blender wrapper when provided.
Choose an isolated output directory. The loader calls a zero-argument function
returning `agentart.model.Model`. It defaults to `build` and executes module-level
Python. Keep publication behind a main guard. Use an adapter recipe for a function
that needs project data.

```powershell
& $aa preview $recipe -Entry staff -ImportRoot $art -OutputDirectory $scratch -Glb
if ($LASTEXITCODE) { throw 'Check the preview diagnostics' }
$report = Get-Content -LiteralPath (Join-Path $scratch 'Report.json') -Raw | ConvertFrom-Json
```

`$art` is the absolute Python import root containing the project's modules,
such as `assets` and `styles`. Use `inspect` in place of `preview` for geometry
alone, or `export -Format glb` for a standalone GLB. Omit `-Glb` in either case.
These commands write JSON to the report file. Resolve only relative names from
its current `artifacts` under the chosen directory. Previous outputs can remain.

When delivering the finished model, include `-Glb` with `preview`, then run
`& $aa view $scratch -Json` after success and [open the interactive preview](../SKILL.md#interactive-preview).
An inspection alone has no model to display.

For repeated edits or live comparisons, copy a trusted recipe into one session.
Keep using its working source, `session build` and `view $s` for each revision.
For example,
given a project with a staff builder and an ignored scratch root:

```powershell
$new = & $aa session new Staff -Recipe $recipe -Entry staff -ImportRoot $art -Root $scratch -Json | ConvertFrom-Json
if (!$new.ok) { throw $new.error }
$s = $new.session_path
```

Keep project palette, scale and mount decisions in the draft. The engine, frozen
draft directory and import root are searched in that order. Sibling draft modules
are not snapshotted. A saved host-dependent session keeps the outputs and version
metadata. To rebuild, bind the trusted project again with
`& $aa session build $s -ImportRoot $art -Json`. Check for version drift.
Use the project's publication workflow only when requested. Standalone renders
do not certify runtime lighting, equipped poses or engine imports.
