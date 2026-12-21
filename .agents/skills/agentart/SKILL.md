---
name: agentart
description: Create, render, inspect or revise procedural 3D assets with AgentArt. Use for editable low-poly props, models and environments, interactive GLB previews, project recipes, and continuing or comparing creative sessions (三维建模、模型预览、继续修改作品).
---

# AgentArt

Use PowerShell 7. Respect the project's pinned AgentArt script and art conventions
when working there. In an AgentArt checkout use its `scripts/agentart.ps1`.
Elsewhere use the installed `agentart` command. For a new build environment try
`$aa = 'agentart'` or set `$aa` to the absolute script path, then run
`$envInfo = & $aa doctor -Json | ConvertFrom-Json`. Check `ok` and
`agentart.repository` to locate this engine's `API.md`. See
[environment and failures](references/troubleshooting.md) if unavailable.
Reading or viewing saved versions needs no Blender or doctor run. For an
existing GLB or preview-only request go straight to [interactive preview](#interactive-preview).

## Choose the work

- For a new piece create one session per design. Put its goal and requested
  constraints in the brief. Prefer a persistent `-Root` for ongoing work.
  For throwaway work omit it and save the chosen version before delivery.
  Respect project scratch locations. Keep unrelated repositories clean.
- For an existing piece, [resume from disk](references/sessions.md) before
  making changes. A title alone need not identify a session.
- For an existing recipe or game style, follow [project workflows](references/workflow.md).
  Only execute trusted Python. A workspace isolates outputs, not code execution.

```powershell
$new = & $aa session new Lantern -Brief 'Handheld, with a visible crystal' -Json | ConvertFrom-Json
if (!$new.ok) { throw $new.error }
$s = $new.session_path
```

## Build, look and deliver

1. Edit the working `model.py` and `Brief.md` at the returned `source` and
   `brief` paths. Record decisions that matter in another conversation.
   Follow [geometry](references/geometry.md) for local frames, solids,
   repeated parts, profiles and paths. See [materials](references/materials.md)
   for swatches, custom UVs, emission and colorways.
2. Run `$b = & $aa session build $s -Message 'First silhouette' -Json | ConvertFrom-Json`.
   Use a message describing the actual change. Check `$LASTEXITCODE` and
   `$b.ok` before opening `$b.artifacts.report` or `$b.artifacts.preview`.
   For failure use the returned diagnostics. Never edit committed snapshots.
3. **Open the actual image.** Use [visual review](references/visual-review.md)
   to decide what to change. Compare useful alternatives at the same framing.
   If a build says `dirty`, check what changed after it froze the draft.
4. [Save the selected revision](references/sessions.md). **Automatically open
   the [interactive preview](#interactive-preview) in the Codex in-app browser**
   for the finished model before responding. Do this for new models, revisions
   and one-off recipes. Skip intermediate test builds, failures and requests
   for files only or no browser.
5. Hand back the local viewer link, preview image, self-contained GLB, editable
   recipe and session path for continuing, plus a comparison if helpful.
   Mention relevant warnings, dependencies and any static bind-pose limitation.
   A session save does not publish to a game.

## Interactive preview

Use the exact artifact selected for delivery. For a saved session use
`$saved.session_path` (its revision is 1). In the original session use
`view $s -Revision $chosen` to pin a specific successful revision.
For a successful `preview -Glb` or `export` use the output directory.
A standalone self-contained GLB path also works.

```powershell
$viewer = & $aa view $saved.session_path -Json | ConvertFrom-Json
if ($LASTEXITCODE -or !$viewer.ok) { throw $viewer.error }
$viewer.url
```

Open the exact returned URL, including its trailing slash, in a **visible**
in-app browser tab. With the CUA browser tool use
`await cua.createBrowserTab("iab", url, { visible: true })`. Reuse this
model's preview tab on subsequent edits by navigating it to the new URL.
Check that the expected model renders and leave the tab open for the user
(`await tab.markDeliverable()` when supported). The command itself only
starts a read-only local server. Each URL shows one snapshot.

If the in-app browser is unavailable, provide the local URL and the PNG.
If the viewer fails, explain briefly and deliver the valid artifacts anyway.
Never upload the model for preview. Rerun `view` to reopen an expired link.
