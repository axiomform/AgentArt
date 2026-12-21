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
        $processes.Add([Diagnostics.Process]::GetProcessById($result.process_id))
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
    $first = Invoke-ViewerTestCommand session build $session -Size 128 -BlenderPath $BlenderPath
    $second = Invoke-ViewerTestCommand session build $session -Variant Ice -BlenderPath $BlenderPath
    $null = Invoke-ViewerTestCommand session restore $session 1
    $one = Invoke-ViewerTestCommand view $session
    $two = Invoke-ViewerTestCommand view $session -Revision 2
    if ($one.name -cne "巡夜 'A'" -or $one.revision -ne 1 -or $two.revision -ne 2 -or $one.url -eq $two.url) {
        throw 'Lost the Unicode name, restored baseline or pinned revision.'
    }
    Test-ViewerBytes $one 'Model.glb' $first.artifacts.glb
    Test-ViewerBytes $two 'Model.glb' $second.artifacts.glb
    Test-ViewerBytes $two 'Preview.png' $second.artifacts.preview
    $info = (Read-ViewerResource $one 'model.json').Content | ConvertFrom-Json
    if (!$info.triangles -or !$info.preview -or $info.revision -ne 1 -or !$info.dimensions.height) {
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
    foreach ($resource in 'Session.json','Revision.json','Report.json','Brief.md','model.py','other.glb') {
        $null = Read-ViewerResource $one $resource 404
    }
    Test-ViewError not_found $session -Revision 99
    Test-ViewError invalid_argument $session -Revision 0
    Test-ViewError invalid_argument $session -Glb
    Test-ViewError invalid_argument $piece.source
    $copy = [IO.Directory]::CreateDirectory("$temp/目录 'B'").FullName
    $file = Join-Path $copy 'Model.glb'
    $report = Join-Path $copy 'Report.json'
    [IO.File]::WriteAllBytes($file, [IO.File]::ReadAllBytes($first.artifacts.glb))
    $raw = Invoke-ViewerTestCommand view $file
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
    # Only the disposable fixture is damaged. View must check the committed hashes.
    [IO.FileInfo]::new($first.artifacts.glb).IsReadOnly = $false
    [IO.File]::WriteAllText($first.artifacts.glb, 'broken')
    Test-ViewError corrupt_revision $session
    Write-Host 'Verified viewer snapshots, revision selection, local routes, CLI errors and standalone GLBs.'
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
