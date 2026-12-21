#Requires -Version 7.0
param([string] $BlenderPath)

$ErrorActionPreference = 'Stop'
$aa = Join-Path $PSScriptRoot '../scripts/agentart.ps1'
$temp = Join-Path ([IO.Path]::GetTempPath()) "AgentArt-Viewer-$([guid]::NewGuid().ToString('N'))"
$processes = [Collections.Generic.List[Diagnostics.Process]]::new()

function Invoke-ViewerTestCommand {
    $result = & $aa @args -Json | ConvertFrom-Json
    if ($LASTEXITCODE -or !$result.ok) { throw "Failed $args. $($result.error)" }
    if ($result.command -eq 'view') {
        if ($result.process_id -notin $processes.Id) {
            $processes.Add([Diagnostics.Process]::GetProcessById($result.process_id))
        }
        if ($result.url -cnotmatch '^http://127\.0\.0\.1:\d+/[0-9a-f]{32}/$' -or $result.idle_seconds -le 0) {
            throw "Invalid viewer endpoint $($result.url)."
        }
    }
    $result
}

function Test-ViewError($Code) {
    $result = & $aa view @args -Json | ConvertFrom-Json
    if (!$LASTEXITCODE -or $result.ok -or $result.code -ne $Code -or $result.url) {
        throw "Expected $Code for $args. Got $result."
    }
}

function Read-ViewerResource($Viewer, $File, $Status = 200, $Method = 'GET') {
    $response = Invoke-WebRequest -Uri ($Viewer.url + $File) -Method $Method -NoProxy -SkipHttpErrorCheck -TimeoutSec 5
    if ($response.StatusCode -ne $Status) { throw "$Method $File returned $($response.StatusCode)." }
    $response
}

function Test-ViewerBytes($Viewer, $Name, $File) {
    $response = Read-ViewerResource $Viewer $Name
    $stream = [IO.MemoryStream]::new($response.Content)
    try {
        if ((Get-FileHash -InputStream $stream).Hash -ne (Get-FileHash -LiteralPath $File).Hash) {
            throw "Wrong artifact for $Name."
        }
    } finally { $stream.Dispose() }
}

try {
    $piece = Invoke-ViewerTestCommand session new "巡夜 'A'" -Root $temp -Recipe "$PSScriptRoot/crystal_sword.py" -Entry sword
    $session = $piece.session_path
    Test-ViewError not_found $session
    $first = Invoke-ViewerTestCommand session build $session -Size 128 -Message '蓝晶' -BlenderPath $BlenderPath
    $one = Invoke-ViewerTestCommand view $session
    $before = (Read-ViewerResource $one 'state.json').Content | ConvertFrom-Json
    if (!$one.live -or $before.current -ne 1 -or $before.status -ne 'ready' -or
        $before.revisions.Count -ne 1 -or $before.revisions[0].message -cne '蓝晶') {
        throw 'The initial live session did not expose one committed revision.'
    }
    $null = Read-ViewerResource $one 'revisions/2/Model.glb' 404
    $second = Invoke-ViewerTestCommand session build $session -Variant Ice -Message 'Ice' -BlenderPath $BlenderPath
    $index = (Read-ViewerResource $one 'state.json').Content
    if ($index -match 'import_root|sha256|model\.py|Brief\.md|diagnostics|attempts/|environment') {
        throw 'The viewer exposed private session data.'
    }
    $after = $index | ConvertFrom-Json
    if ($after.current -ne 2 -or $after.revisions.Count -ne 2 -or $after.revisions[1].parent -ne 1 -or
        $after.revisions[1].message -cne 'Ice' -or $after.session_id -ne $piece.id) {
        throw 'The live viewer missed a commit.'
    }
    Test-ViewerBytes $one 'Model.glb' $second.artifacts.glb
    Test-ViewerBytes $one 'revisions/1/Model.glb' $first.artifacts.glb
    Test-ViewerBytes $one 'revisions/2/Preview.png' $second.artifacts.preview
    $ice = (Read-ViewerResource $one 'revisions/2/model.json').Content | ConvertFrom-Json
    if ($ice.variant -cne 'Ice' -or $ice.revision -ne 2 -or $ice.mounts[0].name -ne 'Grip') {
        throw 'Lost the selected colorway or mount metadata.'
    }
    $again = Invoke-ViewerTestCommand view $session
    if ($again.url -cne $one.url -or $again.process_id -ne $one.process_id -or $again.revision -ne 2) {
        throw 'Repeated view should reuse the live listener and report the new current revision.'
    }
    $two = Invoke-ViewerTestCommand view $session -Revision 2
    $null = Invoke-ViewerTestCommand session restore $session 1
    $restored = (Read-ViewerResource $one 'state.json').Content | ConvertFrom-Json
    if ($one.name -cne "巡夜 'A'" -or $restored.current -ne 1 -or $restored.revisions.Count -ne 2 -or
        $two.live -or $two.revision -ne 2 -or $one.url -eq $two.url) {
        throw 'Lost the Unicode name, restored baseline or pinned revision.'
    }
    $null = Read-ViewerResource $two 'state.json' 404
    $null = Read-ViewerResource $two 'revisions/1/Model.glb' 404
    $failed = & $aa session build $session -Variant NoSuchVariant -BlenderPath $BlenderPath -Json | ConvertFrom-Json
    $failure = (Read-ViewerResource $one 'state.json').Content | ConvertFrom-Json
    if (!$LASTEXITCODE -or $failed.ok -or $failure.status -ne 'failed' -or $failure.current -ne 1 -or
        $failure.revisions.Count -ne 2) { throw 'Failed build changed the preview or was not reported.' }
    Test-ViewerBytes $one 'Model.glb' $first.artifacts.glb
    Test-ViewerBytes $two 'Model.glb' $second.artifacts.glb
    Test-ViewerBytes $two 'Preview.png' $second.artifacts.preview
    $info = (Read-ViewerResource $one 'model.json').Content | ConvertFrom-Json
    if (!$info.triangles -or !$info.preview -or $info.revision -ne 1 -or !$info.dimensions.height -or
        !$info.live -or !$info.textures.BaseColor -or $info.textures.BaseColor -eq $ice.textures.BaseColor) {
        throw 'Missing preview metadata.'
    }
    foreach ($resource in '', 'style.css', 'viewer.js') {
        $response = Read-ViewerResource $one $resource
        if (!$response.RawContentLength -or !$response.Headers['Content-Security-Policy']) {
            throw "Missing or empty viewer resource $resource."
        }
    }
    $null = Read-ViewerResource $one 'model.json' 200 HEAD
    $null = Read-ViewerResource $one 'Model.glb' 405 POST
    foreach ($resource in 'Session.json','Revision.json','Report.json','Brief.md','model.py','other.glb',
        'revisions/1/model.py','revisions/2/Brief.md','revisions/2/Report.json','revisions/1/Revision.json',
        'revisions/0/Model.glb','revisions/3/Model.glb','revisions/01/Model.glb','state.json?path=model.py') {
        $null = Read-ViewerResource $one $resource 404
    }
    # Corrupt only the disposable index, simulating a lost or replaced workspace.
    $manifest = Join-Path $session 'Session.json'
    $original = [IO.File]::ReadAllText($manifest)
    [IO.File]::WriteAllText($manifest, $original.Replace($piece.id, [guid]::NewGuid().ToString('N')))
    $null = Read-ViewerResource $one 'state.json' 503
    [IO.File]::WriteAllText($manifest, $original)
    Test-ViewerBytes $one 'revisions/2/Model.glb' $second.artifacts.glb
    if ([IO.File]::ReadAllText($manifest) -cne $original) { throw 'Browsing history modified the session.' }
    Test-ViewError not_found $session -Revision 99
    Test-ViewError invalid_argument $session -Revision 0
    Test-ViewError invalid_argument $session -Glb
    Test-ViewError invalid_argument $piece.source
    $copy = [IO.Directory]::CreateDirectory("$temp/目录 'B'").FullName
    $file = Join-Path $copy 'Model.glb'
    $report = Join-Path $copy 'Report.json'
    [IO.File]::WriteAllBytes($file, [IO.File]::ReadAllBytes($first.artifacts.glb))
    $raw = Invoke-ViewerTestCommand view $file
    $null = Read-ViewerResource $raw 'state.json' 404
    Test-ViewerBytes $raw 'Model.glb' $file
    $null = Read-ViewerResource $raw 'Preview.png' 404
    Test-ViewError not_found $copy
    $data = Get-Content -LiteralPath $first.artifacts.report -Raw | ConvertFrom-Json
    $data.artifacts.preview = $null
    $data | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $report
    $exported = Invoke-ViewerTestCommand view $copy
    Test-ViewError invalid_argument $copy -Revision 1
    $data.artifacts.glb = '../Model.glb'
    $data | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $report
    Test-ViewError invalid_report $copy
    $data.artifacts.glb = 'Model.glb'
    $data.errors = @('failed inspection')
    $data | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath $report
    Test-ViewError invalid_report $file
    [IO.File]::Delete($report)
    [IO.File]::WriteAllText($file, 'broken')
    Test-ViewError invalid_glb $file
    Test-ViewerBytes $exported 'Model.glb' $first.artifacts.glb
    # Expired listener receipts must not prevent reopening the preview.
    $expired = $processes | Where-Object Id -EQ $one.process_id
    $expired.Kill()
    $expired.WaitForExit()
    $reopened = Invoke-ViewerTestCommand view $session
    if (!$reopened.live -or $reopened.url -eq $one.url -or $reopened.revision -ne 1) { throw 'Stale receipt.' }
    # Only the disposable fixture is damaged. View must check the committed hashes.
    [IO.FileInfo]::new($second.artifacts.glb).IsReadOnly = $false
    [IO.File]::WriteAllText($second.artifacts.glb, 'broken')
    $null = Read-ViewerResource $reopened 'revisions/2/Model.glb' 503
    Test-ViewerBytes $reopened 'Model.glb' $first.artifacts.glb
    [IO.FileInfo]::new($first.artifacts.glb).IsReadOnly = $false
    [IO.File]::WriteAllText($first.artifacts.glb, 'broken')
    Test-ViewError corrupt_revision $session
    Write-Host 'Verified hot reload, history, restore, failure recovery, URL reuse, pinned snapshots and isolated routes.'
} finally {
    foreach ($process in $processes) {
        if (!$process.HasExited) { $process.Kill(); $process.WaitForExit() }
        $process.Dispose()
    }
    if ([IO.Directory]::Exists($temp) -and [IO.Path]::GetDirectoryName($temp) -eq
        [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -and
        [IO.Path]::GetFileName($temp) -match '^AgentArt-Viewer-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $temp -Recurse -Force
    }
}
