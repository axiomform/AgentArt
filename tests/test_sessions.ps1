#Requires -Version 7.0
param([string] $BlenderPath)

$ErrorActionPreference = 'Stop'
$command = (Resolve-Path "$PSScriptRoot/../scripts/agentart.ps1").Path
$root = Join-Path ([IO.Path]::GetTempPath()) "AgentArt 测试 $([guid]::NewGuid().ToString('N'))"

function Invoke-TestSession {
    $json = & $command session @args -Json
    if ($LASTEXITCODE -or $json -isnot [string]) { throw "Expected one successful JSON result: $json" }
    $response = $json | ConvertFrom-Json -AsHashtable
    if (!$response.ok -or $response.command -ne $args[0]) { throw "Invalid result: $json" }
    $response
}

function Test-SessionFailure {
    $json = & $command session @args -Json
    if (!$LASTEXITCODE -or $json -isnot [string]) { throw "Expected a single JSON error: $json" }
    $response = $json | ConvertFrom-Json -AsHashtable
    if ($response.ok -or !$response.code -or !$response.error -or $response.artifacts) { throw "Invalid error: $json" }
    $response
}

function Get-TestHash($File) {
    (Get-FileHash -LiteralPath $File).Hash
}

function Test-LegacyTextures($Path) {
    . "$PSScriptRoot/../scripts/sessions/storage.ps1"
    . "$PSScriptRoot/../scripts/sessions/compare.ps1"
    $state = Read-Session $Path
    $original = Read-Revision $Path $state 1
    $ice = Read-Revision $Path $state 3
    # Simulate older reports in memory, keeping both committed snapshots intact.
    foreach ($snapshot in $original,$ice) {
        foreach ($map in $snapshot.report.materials.textures.psbase.Values) { $map.Remove('sha256') }
        $diff = Get-TextureChanges $original $ice
        if ($diff.hash_source -ne 'glb_png' -or $diff.changed.psbase.Count -ne 1 -or
            !$diff.changed.BaseColor -or ($diff.unknown -join ',') -ne 'Ice') {
            throw 'Expected the selected color to change and the unexported variant to be unknown.'
        }
    }
    $wideIce = Read-Revision $Path $state 2
    if ((Get-TextureChanges $ice $wideIce).changed.psbase.Count) {
        throw 'Geometry changes or missing digests must not imply a recolor.'
    }
}

function Test-Workflow {
    $recipe = "$PSScriptRoot/crystal_sword.py"
    $initial = Get-TestHash $recipe
    $new = Invoke-TestSession new '水晶 剑' -Root $root -Brief '保留细长剑身' -Recipe $recipe -Entry sword
    $other = Invoke-TestSession new '水晶 剑' -Root $root
    $s = $new.session_path
    $list = Invoke-TestSession list -Root $root
    if ($list.sessions.Count -ne 2 -or $list.sessions.id -cnotcontains $new.id -or $s -eq $other.session_path -or
        !(Invoke-TestSession status $s).dirty -or (Invoke-TestSession history $s).revisions.Count) {
        throw 'Expected two distinct workspaces and an unbuilt draft.'
    }

    $first = Invoke-TestSession build $s -Message '初稿' -Size 128 -BlenderPath $BlenderPath
    $one = "$s/revisions/0001"
    $hashes = @{}
    foreach ($file in [IO.DirectoryInfo]::new($one).GetFiles()) {
        if (!$file.IsReadOnly) { throw "Mutable snapshot file: $($file.Name)." }
        $hashes[$file.FullName] = Get-TestHash $file.FullName
    }
    if ($hashes.Count -ne 10 -or $first.revision -ne 1 -or $first.parent -or $first.dirty) { throw 'Invalid first build.' }
    $source = [IO.File]::ReadAllText($new.source)
    [IO.File]::AppendAllText($new.brief, '试试更宽的护手')
    if ((Invoke-TestSession status $s).dirty) { throw 'Brief changes must not invalidate the model.' }
    [IO.File]::WriteAllText($new.source, $source.Replace('mesh, color, packed', 'mesh, color[:, :, :3], packed'))
    $failed = Test-SessionFailure build $s -BlenderPath $BlenderPath
    $status = & pwsh -NoProfile -File $command session status $s -Json | ConvertFrom-Json
    $diagnostic = Get-Content -LiteralPath $failed.diagnostics -Raw | ConvertFrom-Json
    if ($LASTEXITCODE -or !$status.ok -or !$status.dirty -or $status.current -ne 1 -or $status.latest -ne 1 -or
        $status.current_preview -ne $first.artifacts.preview -or $status.last_attempt.stage -ne 'inspect' -or
        $status.last_attempt.diagnostics -ne $failed.diagnostics -or !$diagnostic.errors -or
        $diagnostic.artifacts.glb -or !(Test-Path -LiteralPath $failed.log)) { throw 'Invalid failure recovery.' }

    $wide = $source.Replace('WIDTH = 0.67', 'WIDTH = 0.737').Replace('-.2, 0', '-.25, 0')
    [IO.File]::WriteAllText($new.source, $wide)
    $second = Invoke-TestSession build $s -Message '加宽并调亮' -Variant Ice -BlenderPath $BlenderPath
    if ($second.revision -ne 2 -or $second.frame_from -ne 1 -or $second.settings.size -ne 128) {
        throw 'Expected inherited settings and revision 2.'
    }
    foreach ($file in $hashes.Keys) {
        if ((Get-TestHash $file) -cne $hashes[$file]) { throw "Modified snapshot '$file'." }
    }

    $index = "$s/Session.json"
    $before = Get-TestHash $index
    $comparison = Invoke-TestSession compare $s 1 2
    $diff = $comparison.comparison
    $sheet = [Drawing.Image]::FromFile($comparison.preview)
    try {
        if ($sheet.Width -lt 512 -or $sheet.Height -le 256) { throw 'Missing comparison labels or views.' }
    } finally { $sheet.Dispose() }
    if (!$diff.framing.comparable -or $diff.source_equal -or !$diff.rigging.mounts.changed.Grip -or
        $diff.materials.variant.b -ne 'Ice' -or $diff.geometry.triangles.delta -or
        [math]::Abs($diff.geometry.dimensions.width.percent - 10) -gt 1e-5 -or
        $diff.geometry.vertices.a -eq $diff.export.vertices.a -or $before -cne (Get-TestHash $index) -or
        [IO.File]::ReadAllText($new.source) -cne $wide) { throw 'Incorrect comparison or modified inputs.' }

    [IO.File]::AppendAllText($new.brief, '采用初稿护手')
    [IO.File]::AppendAllText($new.source, '# work in progress')
    $draft = Get-TestHash $new.source
    $brief = Get-TestHash $new.brief
    if ((Test-SessionFailure restore $s 1).code -ne 'dirty_draft') { throw 'Unbuilt draft was not protected.' }
    $restore = Invoke-TestSession restore $s 1 -Backup
    if ($restore.latest -ne 2 -or $restore.current -ne 1 -or $restore.settings.variant -or
        (Get-TestHash $restore.backup) -cne $draft -or (Get-TestHash $new.brief) -cne $brief) {
        throw 'Restore lost the draft, latest revision or brief.'
    }
    [IO.File]::AppendAllText($new.source, "`nraise RuntimeError('deliberate failure')`n")
    $failure = Test-SessionFailure build $s -BlenderPath $BlenderPath
    $status = Invoke-TestSession status $s
    if ($failure.stage -ne 'recipe' -or $status.current -ne 1 -or $status.latest -ne 2 -or
        $status.last_attempt.status -ne 'failed' -or !$status.dirty) { throw 'Invalid baseline after recipe error.' }
    foreach ($case in @{ phase = 'export'; hook = 'write_glb' }, @{ phase = 'render'; hook = '_render' }) {
        $fault = @"
from agentart import rendering

def fail(*args, **kwargs):
    raise RuntimeError('test failure in $($case.phase)')

rendering.$($case.hook) = fail
"@
        [IO.File]::WriteAllText($new.source, "$source`n$fault")
        $failure = Test-SessionFailure build $s -BlenderPath $BlenderPath
        if ($failure.stage -ne $case.phase -or !(Test-Path -LiteralPath $failure.diagnostics) -or
            (Invoke-TestSession status $s).latest -ne 2) { throw "Failed to isolate $($case.phase) error." }
    }
    [IO.File]::WriteAllText($new.source, $source)
    $third = Invoke-TestSession build $s -Message '初稿护手，第二版的蓝色' -Variant Ice -BlenderPath $BlenderPath
    $history = Invoke-TestSession history $s
    $diff = (Invoke-TestSession compare $s 1 3).comparison
    if ($history.revisions.Count -ne 3 -or $history.revisions[2].parent -ne 1 -or $third.frame_from -ne 1 -or
        !$diff.source_equal -or !$diff.framing.comparable -or $diff.materials.variant.b -ne 'Ice' -or
        $diff.materials.textures.changed.psbase.Count -ne 1 -or !$diff.materials.textures.changed.BaseColor -or
        (Get-TestHash $first.artifacts.preview) -eq (Get-TestHash $third.artifacts.preview)) {
        throw 'Lost branch parent, framing or color-only change.'
    }
    Test-LegacyTextures $s

    # A redirected "session new -Json" receipt collides with Session.json on Windows.
    $receipt = Join-Path $root 'session.json'
    $new | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $receipt
    $receiptHash = Get-TestHash $receipt
    $destination = Join-Path $root '选定'
    $before = Get-TestHash $index
    $saved = Invoke-TestSession save $s -Revision 2 -OutputDirectory $destination
    if ((Get-TestHash $receipt) -cne $receiptHash -or
        $saved.id -eq $new.id -or $saved.origin.session_id -ne $new.id -or $saved.origin.revision -ne 2 -or
        $saved.current -ne 1 -or (Get-TestHash $index) -cne $before -or (Get-TestHash $recipe) -cne $initial -or
        (Test-Path -LiteralPath "$destination/attempts") -or (Get-TestHash $saved.brief) -ne (Get-TestHash $second.artifacts.brief)) {
        throw 'Save did not isolate the selected version.'
    }
    $manifest = Get-Content -LiteralPath "$s/revisions/0002/Revision.json" -Raw | ConvertFrom-Json -AsHashtable
    foreach ($name in $manifest.files.Keys) {
        if ((Get-TestHash "$destination/revisions/0001/$name") -cne $manifest.files[$name]) { throw "Save changed $name." }
    }
    # A real index still identifies the source through an alternate path.
    $copy = [IO.Directory]::CreateDirectory("$root/Copy").FullName
    [IO.File]::Copy($index, "$copy/Session.json")
    if ((Test-SessionFailure save $s -Revision 1 -OutputDirectory $destination).code -ne 'already_exists' -or
        (Test-SessionFailure save $s -Revision 1 -OutputDirectory "$s/nested").code -ne 'unsafe_path' -or
        (Test-SessionFailure save $s -Revision 1 -OutputDirectory "$copy/sub/nested").code -ne 'unsafe_path' -or
        [IO.Directory]::Exists("$copy/sub")) {
        throw 'Unsafe save destination accepted.'
    }
    [IO.Directory]::Move($s, (Join-Path $root 'moved'))
    $reopened = Invoke-TestSession status $destination
    if ($reopened.dirty -or $reopened.latest -ne 1 -or $reopened.defaults.variant -ne 'Ice') { throw 'Bad saved defaults.' }
    [IO.File]::WriteAllText($saved.source, $wide.Replace('0.737', '3.0'))
    $crop = Invoke-TestSession build $destination -BlenderPath $BlenderPath
    $diff = (Invoke-TestSession compare $destination 1 2).comparison
    if (!$crop.warnings -or $crop.parent -ne 1 -or $crop.settings.variant -ne 'Ice' -or $diff.framing.comparable -or
        $diff.materials.textures.changed.psbase.Count -or !$diff.warnings.added -or !$diff.framing.reasons) {
        throw 'Expected clipped geometry with unchanged textures.'
    }
    if ((Test-SessionFailure build $destination -BadSwitch).code -ne 'invalid_argument') {
        throw 'Expected a machine-readable option error.'
    }

    foreach ($invalid in @(@{ Clay = $true; Variant = 'Ice' }, @{ DefaultMaterial = $true; Clay = $true },
        @{ Reframe = $true; FrameFrom = 1 }, @{ Layout = 'overview' }, @{ Size = 42 })) {
        if ((Test-SessionFailure build $destination @invalid).code -ne 'invalid_argument') { throw 'Missing flag validation.' }
    }
    $overview = Invoke-TestSession build $destination -Layout overview -Reframe -Size 160 -Clay -BlenderPath $BlenderPath
    $diff = (Invoke-TestSession compare $destination 1 3).comparison
    if ($diff.framing.comparable -or $diff.framing.reasons.Count -lt 2 -or !$diff.materials.clay.b -or
        $overview.frame_from -or $overview.settings.variant) { throw 'Missing layout or resolution mismatch.' }
    [void](Invoke-TestSession restore $destination 2)
    $reset = Invoke-TestSession build $destination -FrameFrom 1 -DefaultMaterial -BlenderPath $BlenderPath
    if ($reset.parent -ne 2 -or $reset.frame_from -ne 1 -or $reset.settings.clay -or $reset.settings.variant -or
        $reset.settings.layout -ne 'standard') { throw 'Incorrect parent, camera selection or material reset.' }
    Write-Host 'Verified session builds, failure isolation, branching, framing, comparisons and independent save.'
}

function Test-ConcurrentBuild {
    $new = Invoke-TestSession new Concurrent -Root $root
    $s = $new.session_path
    $template = [IO.File]::ReadAllText($new.source)
    $barrier = @"
    import time
    from pathlib import Path
    root = Path(r"""$root""")
    (root / 'ready').touch(exist_ok=False)
    for _ in range(300):
        if (root / 'release').exists():
            break
        time.sleep(.1)
    else:
        raise TimeoutError('Test barrier timed out')
"@
    [IO.File]::WriteAllText($new.source, $template.Replace('def build():', "def build():`n$barrier"))
    $frozen = Get-TestHash $new.source
    $job = Start-Job -ArgumentList $command,$s,$BlenderPath -ScriptBlock {
        param($Script, $Workspace, $Blender)
        & $Script session build $Workspace -Size 128 -BlenderPath $Blender -Json
    }
    try {
        $timeout = [datetime]::UtcNow.AddSeconds(30)
        while (![IO.File]::Exists("$root/ready") -and $job.State -eq 'Running' -and [datetime]::UtcNow -lt $timeout) {
            Start-Sleep -Milliseconds 100
        }
        if (![IO.File]::Exists("$root/ready")) { throw "Recipe never started: $(Receive-Job $job)" }
        $active = Invoke-TestSession status $s
        if ($active.last_attempt.status -ne 'running' -or $active.current -or
            (Test-SessionFailure build $s).code -ne 'busy') { throw 'Writer lock or concurrent reader failed.' }
        [IO.File]::WriteAllText($new.source, $template)
        [IO.File]::WriteAllText("$root/release", 'go')
        $built = Receive-Job $job -Wait | ConvertFrom-Json
        if (!$built.ok -or !$built.dirty -or (Get-TestHash $built.artifacts.source) -ne $frozen -or
            [IO.File]::ReadAllText($new.source) -cne $template) { throw 'Frozen build did not preserve an external edit.' }
    } finally {
        [IO.File]::WriteAllText("$root/release", 'go')
        Remove-Job $job -Force
    }

    # Reproduce a process exit between the directory rename and the index rename.
    $index = "$s/Session.json"
    $state = Get-Content -Raw -LiteralPath $index | ConvertFrom-Json -AsHashtable
    $state.last_attempt = @{ id = [guid]::NewGuid().ToString('N'); status = 'running' }
    $state | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $index
    [void][IO.Directory]::CreateDirectory("$s/revisions/0002")
    if ((Invoke-TestSession status $s).latest -ne 1) { throw 'Unpublished version appeared in the index.' }
    $fixed = Invoke-TestSession build $s -DefaultMaterial -BlenderPath $BlenderPath
    if ($fixed.recovery.Count -ne 2 -or $fixed.revision -ne 2 -or $fixed.dirty -or
        !(Test-Path -LiteralPath "$s/attempts/$($state.last_attempt.id)/Failure.json")) {
        throw 'Expected recovery of the interrupted build and orphaned directory.'
    }

    # A restore was interrupted after replacing the source but before moving current.
    $state = Get-Content -Raw -LiteralPath $index | ConvertFrom-Json -AsHashtable
    $state.pending_restore = @{ revision = 1; target_sha256 = $frozen }
    $state | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $index
    [IO.File]::Copy($built.artifacts.source, $new.source, $true)
    $recovered = Invoke-TestSession compare $s 1 2
    $status = Invoke-TestSession status $s
    if (!$recovered.recovery -or $status.pending_restore -or $status.dirty -or $status.current -ne 1 -or
        $status.latest -ne 2) { throw 'Interrupted restore was not reconciled.' }
    Write-Host 'Verified concurrent access, frozen input, interrupted build and restore recovery.'
}

function Test-Integrity {
    $s = Join-Path $root 'moved'
    $dest = Join-Path $root 'incomplete'
    $dir = "$s/revisions/0002"
    foreach ($name in 'model.py','Preview.png') { [IO.FileInfo]::new("$dir/$name").IsReadOnly = $false }
    [IO.File]::AppendAllText("$dir/model.py", '# changed')
    $damaged = Test-SessionFailure restore $s 2
    if ($damaged.code -ne 'corrupt_revision' -or $damaged.error -notlike '*model.py*') { throw 'Checksum mismatch accepted.' }
    [IO.File]::Delete("$dir/Preview.png")
    if ((Test-SessionFailure compare $s 1 2).code -ne 'corrupt_revision' -or
        (Test-SessionFailure save $s -Revision 2 -OutputDirectory $dest).error -notlike '*Preview.png*' -or
        (Test-Path -LiteralPath $dest)) { throw 'Incomplete snapshot used or published.' }
    $history = Invoke-TestSession history $s
    if (!$history.revisions[1].error -or !$history.revisions[0].triangles) { throw 'Corruption hid healthy revisions.' }
    [void](Invoke-TestSession compare $s 1 3)

    # Even recomputed checksums must not allow a report to escape a revision.
    $dir = "$s/revisions/0003"
    foreach ($name in 'Report.json','Revision.json') { [IO.FileInfo]::new("$dir/$name").IsReadOnly = $false }
    $state = Get-Content -Raw -LiteralPath "$s/Session.json" | ConvertFrom-Json -AsHashtable
    $rev = Get-Content -Raw -LiteralPath "$dir/Revision.json" | ConvertFrom-Json -AsHashtable
    $rev.files['Keys'] = '../../model.py'
    $rev.files['Count'] = 9
    $rev | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath "$dir/Revision.json"
    $state.revisions[2].sha256 = Get-TestHash "$dir/Revision.json"
    $state | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath "$s/Session.json"
    if ((Test-SessionFailure save $s -Revision 3 -OutputDirectory $dest).error -notlike '*Invalid file list*') {
        throw 'Manifest keys masked a path outside the snapshot.'
    }
    $rev.files.Remove('Keys')
    $rev.files.Remove('Count')
    $report = Get-Content -Raw -LiteralPath "$dir/Report.json" | ConvertFrom-Json -AsHashtable
    $report.preview.views.Front.file = '../../model.py'
    $report | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath "$dir/Report.json"
    $rev.files['Report.json'] = Get-TestHash "$dir/Report.json"
    $rev | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath "$dir/Revision.json"
    $state.revisions[2].sha256 = Get-TestHash "$dir/Revision.json"
    $state | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath "$s/Session.json"
    if ((Test-SessionFailure save $s -Revision 3 -OutputDirectory $dest).error -notlike '*Report.json*') {
        throw 'Unsafe view path accepted.'
    }
    $state.schema_version = 2
    $state | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath "$s/Session.json"
    if ((Test-SessionFailure status $s).code -ne 'unsupported_schema') { throw 'Unknown schema accepted.' }

    # Exercise the destination transaction without a fault-injection switch in the CLI.
    . "$PSScriptRoot/../scripts/sessions/storage.ps1"
    . "$PSScriptRoot/../scripts/sessions/workspace.ps1"
    try {
        Publish-Workspace $dest $state {
            param($Directory)
            [IO.File]::WriteAllText((Join-Path $Directory 'model.py'), 'partial')
            throw 'Copy interrupted'
        }
        throw 'Expected a copy error.'
    } catch {
        if ($_.Exception.Message -ne 'Copy interrupted' -or [IO.Directory]::Exists($dest)) { throw }
    }
    Write-Host 'Verified incomplete, corrupt and out-of-bounds snapshots and interrupted save.'
}

function Test-ProjectBinding {
    $project = [IO.Directory]::CreateDirectory("$root/Project").FullName
    $art = [IO.Directory]::CreateDirectory("$project/Art").FullName
    $style = Join-Path $art 'style.py'
    $template = [IO.File]::ReadAllText("$PSScriptRoot/../scripts/sessions/model.py")
    [IO.File]::WriteAllText($style, $template)
    $git = Get-Command git -CommandType Application -ErrorAction Ignore
    if ($git) {
        & git -C $project init --quiet
        & git -C $project -c core.autocrlf=false add -- Art/style.py
        & git -C $project -c user.name=Test -c user.email=test@example.invalid -c commit.gpgsign=false commit -qm initial
        if ($LASTEXITCODE) { throw 'Cannot set up a temporary host repository.' }
    }
    $new = Invoke-TestSession new Bound -Root $root -ImportRoot $art
    $s = $new.session_path
    [IO.File]::WriteAllText($new.source, 'from style import build')
    $first = Invoke-TestSession build $s -Size 128 -BlenderPath $BlenderPath
    [IO.File]::WriteAllText($style, $template.Replace('46, 155, 225', '235, 110, 50'))
    $status = Invoke-TestSession status $s
    if ($status.dirty -or ($git -and ($status.dependencies.status -ne 'drift' -or
        $status.dependencies.actual.relative_path -ne 'Art'))) { throw 'Project changes and draft changes were conflated.' }
    $relocated = Join-Path $root 'Relocated'
    [IO.Directory]::Move($project, $relocated)
    if ((Test-SessionFailure build $s).code -ne 'missing_dependency' -or
        (Invoke-TestSession status $s).dependencies.status -ne 'missing') { throw 'Missing import root ignored.' }
    $saved = Invoke-TestSession save $s -Revision 1 -OutputDirectory "$root/Detached"
    $path = $saved.session_path
    foreach ($file in "$path/Session.json", "$path/revisions/0001/Revision.json") {
        if ([IO.File]::ReadAllText($file).Contains('Project')) { throw 'Local binding leaked into portable metadata.' }
    }
    if ((Invoke-TestSession status $path).dependencies.status -ne 'unbound' -or
        (Test-SessionFailure build $path).code -ne 'missing_dependency') { throw 'Expected an explicit rebind.' }
    $rebuilt = Invoke-TestSession build $path -ImportRoot "$relocated/Art" -FrameFrom 1 -BlenderPath $BlenderPath
    $diff = (Invoke-TestSession compare $path 1 2).comparison
    $textures = $diff.materials.textures
    $color = $textures.changed.BaseColor
    if (!$diff.source_equal -or !$diff.framing.comparable -or
        $textures.hash_source -ne 'rgba8' -or $textures.unknown.Count -or $textures.changed.psbase.Count -ne 1 -or
        $color.a.width -ne $color.b.width -or $color.a.height -ne $color.b.height -or $color.a.sha256 -eq $color.b.sha256 -or
        (Get-TestHash $first.artifacts.preview) -eq (Get-TestHash $rebuilt.artifacts.preview) -or
        (Invoke-TestSession status $path).dependencies.import_root -ne (Join-Path $relocated 'Art')) {
        throw 'Project rebind did not use the relocated dependency.'
    }
    Write-Host 'Verified project drift, unavailable dependencies, migration and explicit rebinding.'
}

try {
    Test-Workflow
    Test-ConcurrentBuild
    Test-Integrity
    Test-ProjectBinding
} finally {
    if ([IO.Directory]::Exists($root) -and [IO.Path]::GetDirectoryName($root) -eq
        [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -and
        [IO.Path]::GetFileName($root) -match '^AgentArt 测试 [a-f0-9]{32}$') {
        Remove-Item -LiteralPath $root -Force -Recurse
    }
}
