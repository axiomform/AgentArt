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

## Run a recipe

Use the [Python API](API.md) in a script. The launcher resolves the pinned
executable without arguments. With `-Script`, it runs the entry point in
background mode. For example, run the bundled recipes with an output
directory as the first argument.

```powershell
$output = [IO.Directory]::CreateDirectory("$PWD/Build/Models").FullName
./scripts/blender.ps1 -Script tests/build.py -ScriptArgs $output
```
