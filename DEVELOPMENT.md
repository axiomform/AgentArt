# AgentArt development

## Set up a checkout

Use PowerShell 7. Run [setup](scripts/setup.ps1) in a trusted checkout to
prepare Blender and install a user command and the [AgentArt skill](.agents/skills/agentart/SKILL.md).
On Windows it adds
`~/.local/bin` to the user PATH only when needed. Start a fresh terminal
after a PATH change. The launcher in `~/.local/bin/agentart.ps1` points at
this checkout. Keep it in place. Use `-Local` for a project pin to leave
the user command, skill and PATH alone. A custom `-BinDirectory` puts the script
in a directory you manage on PATH. Setup refuses to replace a conflicting
launcher. To detach, remove only the generated launcher after inspecting
its target. The bin directory may contain unrelated tools.

Setup links the skill from this checkout into `$CODEX_HOME/skills/agentart`
(default `~/.codex/skills/agentart`). The Windows directory junction follows
checkout updates. Use `-NoSkill` to install only the command. Setup leaves
an unrelated skill of the same name untouched. To detach the link, check
its target and remove the junction itself without recursing. In a fresh
Codex conversation, try “Use $agentart to build a brass lantern. Review
its four views and save a GLB with the source.”

```powershell
./scripts/setup.ps1
agentart doctor
agentart doctor -Json
```

To reuse a compatible installation, pass `-BlenderPath <blender.exe>` to
setup. The validated absolute path is saved in this checkout's ignored
`Build/BlenderPath.txt`. Rerun with another path if the executable moves.
Remove this file to return to checkout defaults. Commands accept a one-off
`-BlenderPath` override. Hosts passing `-InstallDirectory` to the Blender
launcher keep their own tool location. Neither mode selects a global engine
in place of a project pin.

```powershell
./scripts/setup.ps1 -Local -BlenderPath 'D:/Tools/Blender/blender.exe'
./scripts/agentart.ps1 doctor -Json
```

[Doctor](scripts/doctor.ps1) checks the pinned executable, builds the small
session template at 128 pixels per view and verifies the stored snapshot
in a disposable directory. It never downloads tools. Read `ok`, `agentart`,
`blender` and `capabilities` in JSON mode. On failure the exit code is
nonzero and `code` and `error` describe the failure.

## Verify the engine

Run these commands at the repository root. The [launcher](scripts/blender.ps1)
installs Blender 4.5.18 LTS for Windows x64 under `Build/Tools/Blender/`
after checking the [archive checksum](https://download.blender.org/release/Blender4.5/blender-4.5.18.sha256).
It uses Blender's bundled Python and NumPy. Supply `-BlenderPath` for an
existing installation of the pinned version. A host project can set
`-InstallDirectory` to share its local installation.

```powershell
pwsh -File scripts/setup.ps1 -Local
pwsh -File scripts/verify.ps1
```

[Verification](scripts/verify.ps1) exercises [frames and lofts](tests/test_geometry.py),
[solids](tests/test_primitives.py) and [path construction](tests/test_paths.py).
It compares FBX and PNG bytes from two separate Blender processes under
`Build/Verification/`, including a rigged pulley built with local frames.
The [shader channel tests](tests/test_channels.py) reimport a skinned
plume and a mirrored sweep from FBX, checking corner data, seams, bone
weights and atlas pixels. They rotate the imported tip bone to verify
that the base stays fixed, then read raw GLB texture coordinates and
check all three UV sets after import. The plume FBX and its three PNGs
must match byte for byte with and without a preceding preview and GLB.

The suite [round-trips the standalone examples](tests/test_examples.py) through GLB,
checks the original lantern positions, face order, UVs and both sets of RGBA8 bytes,
[checks diagnostics](tests/test_inspection.py), [renders a test model](tests/test_rendering.py)
and [reads GLBs back](tests/test_glb.py) to check embedded pixels, triangle
corners, normals, UVs, mount transforms and FBX export after GLB. Repeat
after changing the engine. The [FBX exporter](src/agentart/export.py) fixes the
timestamp and object IDs using Blender internals. Recheck those hooks when
upgrading Blender.

The [session tests](tests/test_sessions.ps1) use temporary workspaces and
standalone recipes. The optional [AgentMMO checks](tests/test_session_host.ps1)
use this checkout's engine for shield framing, staff mounts, character color
variants and a courtyard overview. They also run the host generator with
`--check` for all 13 targets. No host is needed for the default suite.

```powershell
pwsh -File scripts/verify.ps1 -AgentMMORoot ../AgentMMO
```

## Try the modelling examples

Each standalone recipe returns one mesh. Run these from the checkout to
write four views, a contact sheet, a diagnostic report and a textured GLB.

```powershell
./scripts/agentart.ps1 preview examples/arcane_lantern.py -Size 896 -Glb -OutputDirectory Build/Examples/Lantern
./scripts/agentart.ps1 preview examples/watchtower.py -Size 896 -Glb -OutputDirectory Build/Examples/Watchtower
./scripts/agentart.ps1 preview examples/clockwork_beetle.py -Size 896 -Glb -OutputDirectory Build/Examples/Beetle
./scripts/agentart.ps1 preview examples/luminous_plume.py -Size 512 -Glb -OutputDirectory Build/Examples/LuminousPlume
./scripts/blender.ps1 -Script examples/luminous_plume.py -ScriptArgs Build/Examples/LuminousPlume
```

- [Tidekeeper](examples/arcane_lantern.py) combines millimetre sections,
  a closed orbit and individually colored crystal facets. See below for the
  warm and cool versions.
- [Sunreach](examples/watchtower.py) reuses four local wall frames,
  extrudes arch stones and repeats beams and gallery rails. The `Beacon`
  mount marks the center of the hanging light.
- [Verdigris](examples/clockwork_beetle.py) uses nested orientations for
  its gears, mirrored legs and shell sections. The `Winder` mount follows
  the yaw of the key.
- [Luminous plume](examples/luminous_plume.py) joins a brass ferrule to a
  curved, emissive loft. The last command writes `LuminousPlume.fbx` with
  two bones plus sibling base color, metallic/smoothness and emission PNGs.
  The preview command writes a static `Model.glb`. Both preserve the
  [optional channels](API.md#optional-shader-channels).

See the [modelling API](API.md#build-a-mesh) for units, profile conventions
and the difference between an open end and a closed path.

## View a finished model

The [AgentArt skill](.agents/skills/agentart/SKILL.md) opens the finished
model in the Codex in-app browser after reviewing the Blender images.
In a terminal, run `view` and open the URL it prints in a WebGL 2 browser.
The original build, export and preview commands stay non-interactive.

```powershell
./scripts/agentart.ps1 preview examples/arcane_lantern.py -Glb -OutputDirectory Build/Examples/Lantern
./scripts/agentart.ps1 view Build/Examples/Lantern
./scripts/agentart.ps1 view Build/Examples/Lantern/Model.glb
```

### Follow a working session

Start the viewer once after the first successful build. Open the URL in
the Codex browser and keep that tab while editing `$s/model.py`.

```powershell
$viewer = & ./scripts/agentart.ps1 view $s -Json | ConvertFrom-Json
if ($LASTEXITCODE -or !$viewer.ok) { throw $viewer.error }
$viewer.url
# After editing the recipe, publish another revision in the same workspace.
./scripts/agentart.ps1 session build $s -Message 'Adjust proportions'
```

- **实时** follows the atomically published `current` revision, including
  restores. The visible page checks every 1.5 seconds and refreshes on
  returning to the tab. Failed builds leave the last good model visible.
  Repeating `view $s` reuses the URL and process while the listener is
  available. Keep using the working session after `session save`. Each
  delivery copy starts an independent history.
- Pick a historical revision to pause following. **跟随** returns to the
  current revision. No browser action writes to the workspace. **对比**
  starts with the selected version and its parent when available. Choose
  any two versions. A stays fixed while B follows builds, unless a restore
  makes them identical. Both panels use one camera and world scale.
  **对比详情** shows B minus A and compares the selected texture digests.
  Older reports without digests show unknown changes. Use `session compare`
  for the full report and its GLB fallback.
- Model changes preserve pan, orbit, zoom, projection scale, lighting,
  background and display mode. The camera also survives a same-tab reload
  when session storage is enabled. Press **F** to reframe both models.
  **挂点** toggles mesh attachment labels. **详情** includes warnings.
  **四视图** opens the Blender sheet for each selected version.
- Use `agentart view $s -Revision 1` to serve only one pinned snapshot.
  Export directories and standalone GLBs are also static snapshots.
  A build directory needs a successful v2 report declaring `Model.glb`.
  A standalone, self-contained GLB can be viewed without a report.
- Drag to orbit, right-drag to pan and scroll to zoom. Press **F** to fit
  the current angle. The standard views follow the recipe axes. Choose
  materials, clay or wireframe and change the light or background. The
  footer lists triangles and width × height × depth. Rigged AgentArt
  exports are static. Use **四视图** to check the original Blender sheet
  when present. Browser lighting can differ from Blender or the game.
- The [viewer process](scripts/viewer/server.ps1) serves the UI, summary,
  GLB and optional sheet on a random loopback port under a unique path.
  Live links also expose committed revision numbers, messages and times.
  The browser requests resources by revision so an intervening build
  cannot mix versions. The server checks snapshots on load and holds
  at most two sets of model bytes. No Blender, Node.js,
  external assets or recipe execution are needed to view an export.
  JSON includes `url`, `name`, `revision`, `live`, `process_id` and `idle_seconds`.
  A temporary receipt under `%TEMP%/AgentArt/Viewers` locates a live
  listener for the same session, checkout and viewer build.
  A live tab keeps the process alive. Ten minutes without requests
  ends the process. Reopen with `view` if the link has expired.

### Develop the viewer

The static [HTML](viewer/index.html) and [CSS](viewer/style.css) are served
directly. After changes to [TypeScript](viewer/src/main.ts) or dependencies,
rebuild the checked-in `viewer/dist/viewer.js.gz` bundle with Node.js 22.14+
and open a new viewer URL. The bundle includes Three.js and its MIT license.

```powershell
Push-Location viewer
npm ci
npm test
npm run build
Pop-Location
pwsh -File tests/test_viewer.ps1
```

The Node tests exercise framing, camera persistence, history selection and
out-of-order loads. The [CLI tests](tests/test_viewer.ps1) exercise real
builds, failures, restores, URL reuse, expiry and HTTP route isolation
as part of `scripts/verify.ps1`.

## Continue a creative session

Use one workspace per model. `session new` returns a unique path even when
names match. Without `-Root` the workspace lives under
`%TEMP%/AgentArt/Sessions` and may be cleared. Specify a persistent root
to retain the entire history. Edit the working `model.py` and keep goals,
constraints, decisions and next steps in `Brief.md`. A new session includes
a runnable `build()` template. Alternatively, copy a trusted single-file
recipe with `-Recipe` and choose its zero-argument function with `-Entry`.

This example uses the [crystal sword](tests/crystal_sword.py) to keep the
first guard and the second color. Run it from the repository root using a
fresh save destination.

```powershell
$aa = './scripts/agentart.ps1'
$new = & $aa session new CrystalSword -Root ./Build/Sessions -Brief 'Keep the slim blade' `
    -Recipe ./tests/crystal_sword.py -Entry sword -Json | ConvertFrom-Json
$s = $new.session_path
& $aa session build $s -Message 'First proportions'
$draft = [IO.File]::ReadAllText($new.source)
[IO.File]::WriteAllText($new.source, $draft.Replace('WIDTH = 0.67', 'WIDTH = 0.737'))
& $aa session build $s -Variant Ice -Message 'Widen the guard and brighten the crystal'
& $aa session compare $s 1 2
& $aa session restore $s 1
& $aa session build $s -Variant Ice -Message 'Original guard with the ice color'
& $aa session history $s
& $aa session save $s -Revision 2 -OutputDirectory ./Build/SelectedSword
& $aa session status ./Build/SelectedSword -Json
```

### Make a lantern with two light colors

The standalone [Tidekeeper recipe](examples/arcane_lantern.py) builds a
six-sided brass lantern with a floating crystal. `Grip` sits at the top of
the handle. `LightOrigin` marks the crystal center for a host light. The
static GLB contains emissive surfaces. Run from the checkout after setup.

```powershell
$piece = agentart session new Tidekeeper -Root ./Build/Sessions -Recipe ./examples/arcane_lantern.py -Json | ConvertFrom-Json
if (!$piece.ok) { throw $piece.error }
$s = $piece.session_path
agentart session build $s -Size 896 -Message 'Blue crystal'
$recipe = [IO.File]::ReadAllText($piece.source)
[IO.File]::WriteAllText($piece.source, $recipe.Replace('WARM = False', 'WARM = True'))
agentart session build $s -Message 'Amber crystal'
agentart session compare $s 1 2
```

The recipe switch updates both base color and emission. The `-Variant`
option only replaces base color. Compare the two sheets at the inherited
framing, then use `session save` to keep either version.

### Resume in a new process

`session list [-Root <directory>]` reads only immediate workspace manifests.
Use the returned `session_path` and brief to identify the work. For a known
path, start with `session status <path> -Json` and read the returned `brief`
and `source` files. Only `build` starts Blender. Use `-BlenderPath` on each
build for a non-default installation. Other commands never run a recipe.

| Field | Meaning |
| --- | --- |
| `current` | Baseline for the draft, next parent and default framing. Initially null. |
| `latest` | Highest committed number, unchanged by restore. |
| `dirty` | The source differs from the baseline or has never been built. Editing the brief alone keeps a clean draft clean. |
| `last_attempt` | Build ID, status, frozen input hashes and settings, plus the revision or failure stage and diagnostics. |
| `current_preview`, `artifacts` | Absolute paths for the current successful baseline. They can predate an edit or a failed attempt. |
| `dependencies`, `disk_bytes` | Project binding and drift warnings, and total workspace size. History is never pruned. |

Every command accepts `-Json`. Standard output contains one object with
`ok`, `command` and command-specific fields. A failed command exits nonzero
with `code` and `error`. A successful status query can describe a failed
build. Check `last_attempt.status` and read `last_attempt.diagnostics` before
editing the draft. A failed build returns no successful artifacts.

### Build, compare and restore

- `build` freezes the two working files and settings, then uses the combined
  `preview -Glb` path once. A successful result includes `revision`, `parent`,
  `warnings`, `dirty`, `artifacts` and `log`. Edits made during rendering stay
  in the draft. Rebuilding identical source is allowed.
- The first build uses automatic framing, `standard` and 512 pixels per view.
  Later builds inherit the current revision's layout, size and material.
  Override with `-Size` (128–2048) and one of `-Variant <key>`, `-Clay` or
  `-DefaultMaterial`. Clay affects only images. Use `-FrameFrom <number>`
  to lock to a different revision or `-Reframe` to fit anew. Switching
  layouts requires `-Reframe`.
- `compare <path> A B` places saved sheets side by side using Windows
  System.Drawing. `Comparison.json` records **B minus A** in metres, mesh
  and GLB counts, materials, rigging, attachments, warnings and source
  equality. Paths inside this report are relative to the workspace.
  Check `framing.comparable` and `framing.reasons` before judging proportions.
  Layouts, view order and sizes must match, all target coordinates, scales
  and spans must agree within absolute or relative tolerance 1e-6, and
  neither model may extend outside the frame.
- `comparison.materials.textures` lists `added`, `removed` and `changed` maps.
  Entries under `changed` have `a` and `b` records with dimensions and a
  SHA-256 digest when available.
  In a comparison, `BaseColor` follows each revision's selected variant.
  Named variant entries describe the recipe's available color maps.
  `hash_source` is `rgba8` for source pixels. If either report predates
  texture digests, both sides use embedded PNG bytes (`glb_png`) without
  running Blender or modifying the snapshots. The `unknown` list identifies
  common maps whose contents cannot be compared, such as unused variants
  absent from old GLBs. PNG encoding differences can affect this fallback.
- `restore <path> N` restores the source and settings while keeping the live
  brief and later versions. Use `-Backup` to preserve unbuilt edits under
  `backups/` before switching. `history` shows parents, messages, timestamps,
  metrics and warnings, including errors for any damaged snapshots.

### Save a version and rebind host imports

`save` requires a revision and a new destination outside the source.
It verifies a sibling copy before renaming it into place. The new workspace
starts at revision 1 with its own ID, the selected source, brief and unchanged
artifacts. `origin` identifies the original session and revision. Other
versions, the live draft and build logs stay in the source workspace.

```powershell
$art = (Resolve-Path ../AgentMMO/Client/Art).Path
$staff = & $aa session new Staff -ImportRoot $art -Recipe "$art/assets/player_equipment.py" `
    -Entry staff -Json | ConvertFrom-Json
& $aa session build $staff.session_path
& $aa session save $staff.session_path -Revision 1 -OutputDirectory ./Build/SavedStaff
& $aa session build ./Build/SavedStaff -ImportRoot $art
```

The loader searches the engine, frozen recipe directory and host import
root in that order. Use trusted Python only. Workspace isolation does not
restrict file access. The host binding is local and a successful
`build -ImportRoot` updates it. A saved workspace retains the relative
import position, Git commit and dirty flag when available, and needs an
explicit rebind before rebuilding. Missing Git information is unknown.
External modules, data, local edits and random inputs are outside the
snapshot. Existing versions remain viewable and exportable without the host.

### Workspace format and recovery

[Session storage](scripts/sessions/storage.ps1) uses a schema 1 `Session.json`
index. Each committed number selects `revisions/0001/` or its numbered
equivalent and pins the SHA-256 of its schema 1 `Revision.json`. This manifest
records the parent, UTC timestamp, message, settings, environment and hashes
of `model.py`, `Brief.md`, the [v2 report](API.md#export-a-glb), `Model.glb`,
`Preview.png` and the four PNGs listed by `preview.views`. Treat these files
as read-only. Rigged GLBs are static bind-pose snapshots.

Build attempts keep inputs, logs and diagnostics under `attempts/<id>/`.
Only a successful, verified snapshot is moved into `revisions/` and published
by atomic index replacement. Writers acquire an exclusive workspace lock.
On `busy`, wait for the other writer. Readers can still access committed
versions. The next writer reports `recovery` after isolating unpublished
directories or reconciling an interrupted restore against the draft hash.
Comparisons are disposable and can be regenerated under `comparisons/`.

## Inspect, export or preview a recipe

Use the [command script](scripts/agentart.ps1) to run a trusted Python
recipe in background Blender. The default entry is a zero-argument
`build()` returning a [Model](API.md#inspect-a-model). Select another
function with `-Entry`. The [loader](src/agentart/recipe.py) runs the
recipe as a module, so put publication code behind an
`if __name__ == "__main__":` guard.

```powershell
./scripts/agentart.ps1 inspect tests/build.py -Entry hinge
./scripts/agentart.ps1 export tests/build.py -Entry post -Format glb
./scripts/agentart.ps1 preview tests/build.py -Entry post -Glb
./scripts/agentart.ps1 preview tests/build.py -Entry arm
./scripts/agentart.ps1 preview tests/test_rendering.py -OutputDirectory Build/Color
./scripts/agentart.ps1 preview tests/test_rendering.py -OutputDirectory Build/Clay `
    -Clay -FrameFrom Build/Color/Report.json
```

All commands write `Report.json` and print the paths of their outputs.

| Command | Additional files | Default directory |
| --- | --- | --- |
| `inspect` | None | `Build/Inspect/<recipe>` |
| `export -Format glb` | `Model.glb` | `Build/Export/<recipe>` |
| `preview` | `Preview.png` and four transparent views | `Build/Preview/<recipe>` |
| `preview -Glb` | The same five images and `Model.glb` | `Build/Preview/<recipe>` |

The combined command constructs and inspects the model once. GLB is
the default and only CLI export format. See [GLB snapshots](API.md#export-a-glb)
for the rigging limits. `-Variant` applies to both the GLB and the images.
Blender 4.5.18 may warn about multiple texture samplers when it combines
metallic and roughness. Both inputs share one image and sampler here.
The [GLB test](tests/test_glb.py) checks both channels after export.

The default directory name includes the entry for functions other than
`build`. Use separate `-OutputDirectory` values to keep previous runs.
Check the exit code and the report's `artifacts` before opening files.
A failed inspection writes diagnostics without replacing the previous
images or GLB. Older files may remain when requesting fewer outputs.

| Option | Use |
| --- | --- |
| `-Size 512` | Set the width and height of each view in pixels. |
| `-Layout overview` | Render a top view and three elevated views for terrain or maps. |
| `-Variant BlueBaseColor` | Use a key from `model.variants` as the color map. |
| `-Clay` | Render matte clay images. Omit `-Variant` in this mode. The GLB retains its colors. |
| `-FrameFrom <Report.json>` | Lock the framing to a previous preview of the same layout. |
| `-ImportRoot <directory>` | Add the host's Python import root after the recipe directory. |
| `-BlenderPath <executable>` | Use an existing installation of the pinned version. |

For example, given a sibling AgentMMO checkout, preview the staff
directly from the recipe without running the game's generator or Unity.

```powershell
$art = (Resolve-Path ../AgentMMO/Client/Art).Path
./scripts/agentart.ps1 preview "$art/assets/player_equipment.py" -Entry staff -Glb `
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
