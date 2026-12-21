# AgentArt development

Use PowerShell 7 at the repository root. The [launcher](scripts/blender.ps1)
installs Blender 4.5.18 LTS for Windows x64 under `Build/Tools/Blender/`
after checking the [archive checksum](https://download.blender.org/release/Blender4.5/blender-4.5.18.sha256).
It uses Blender's bundled Python and NumPy. Supply `-BlenderPath` for an
existing installation of the pinned version. A host project can set
`-InstallDirectory` to share its local installation.

```powershell
pwsh -File scripts/blender.ps1 -Install
pwsh -File scripts/verify.ps1
```

[Verification](scripts/verify.ps1) compares the FBX and PNG bytes from
two separate Blender processes under `Build/Verification/`. It also
[checks diagnostics](tests/test_inspection.py) and [renders a test model](tests/test_rendering.py)
to check atlas orientation, framing and export after preview. Repeat
after changing the engine. The [FBX exporter](src/agentart/export.py) fixes the
timestamp and object IDs using Blender internals. Recheck those hooks when
upgrading Blender.

## Preview a recipe

Use the [preview command](scripts/agentart.ps1) to run a trusted Python
recipe in background Blender. The default entry is a zero-argument
`build()` returning a [Model](API.md#inspect-a-model). Select another
function with `-Entry`. The recipe runs as a module, so put publication
code behind an `if __name__ == "__main__":` guard.

```powershell
./scripts/agentart.ps1 preview tests/build.py -Entry arm
./scripts/agentart.ps1 preview tests/test_rendering.py -OutputDirectory Build/Color
./scripts/agentart.ps1 preview tests/test_rendering.py -OutputDirectory Build/Clay `
    -Clay -FrameFrom Build/Color/Report.json
```

The command prints the paths of `Preview.png` and `Report.json`. It also
writes one transparent PNG per view. The default output is under this
checkout's `Build/Preview/<recipe>`, with the entry appended for functions
other than `build`. Use a separate `-OutputDirectory` to keep previous
renders. Check the exit code before reading any images. A failed
inspection writes diagnostics without replacing the last successful PNGs.

| Option | Use |
| --- | --- |
| `-Size 512` | Set the width and height of each view in pixels. |
| `-Layout overview` | Render a top view and three elevated views for terrain or maps. |
| `-Variant BlueBaseColor` | Use a key from `model.variants` as the color map. |
| `-Clay` | Replace the material with matte clay. Omit `-Variant` in this mode. |
| `-FrameFrom <Report.json>` | Lock the framing to a previous preview of the same layout. |
| `-ImportRoot <directory>` | Add the host's Python import root after the recipe directory. |
| `-BlenderPath <executable>` | Use an existing installation of the pinned version. |

For example, given a sibling AgentMMO checkout, preview the staff
directly from the recipe without running the game's generator or Unity.

```powershell
$art = (Resolve-Path ../AgentMMO/Client/Art).Path
./scripts/agentart.ps1 preview "$art/assets/player_equipment.py" -Entry staff `
    -ImportRoot $art -BlenderPath (& "$art/blender.ps1")
```

For builders that need project data, use a short wrapper with a
zero-argument entry. For example, save this in `Build/map.py` and run
`./scripts/agentart.ps1 preview Build/map.py -ImportRoot $art -Layout overview`
with the local Blender installation.

```python
from assets import courtyard
from assets.navigation import NavigationSource

def build():
    return courtyard.build(NavigationSource("Courtyard"))
```

See the [preview API](API.md#preview-a-model) for view directions, units
and model ownership.

## Run a recipe

Use the [Python API](API.md) in a script. The launcher resolves the pinned
executable without arguments. With `-Script`, it runs the entry point in
background mode. For example, run the bundled recipes with an output
directory as the first argument.

```powershell
$output = [IO.Directory]::CreateDirectory("$PWD/Build/Models").FullName
./scripts/blender.ps1 -Script tests/build.py -ScriptArgs $output
```
