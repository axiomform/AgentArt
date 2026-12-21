# Exercise the actual session pipeline with a trusted miniature recipe, independent of the caller's directory.
param($Options)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/runtime.ps1"
$cli = Join-Path $PSScriptRoot 'agentart.ps1'
$repo = Split-Path -Parent $PSScriptRoot
$caps = [ordered]@{ inspection = $false; rendering = $false; glb = $false; sessions = $false }
$result = [ordered]@{
    ok = $false
    command = 'doctor'
    agentart = [ordered]@{
        version = '2.0.0-dev'
        repository = $repo
        entry = $cli
        skill = Join-Path $repo '.agents/skills/agentart/SKILL.md'
    }
    powershell = $PSVersionTable.PSVersion.ToString()
    blender = [ordered]@{ required = "$AgentArtBlenderVersion LTS"; available = $false; version = $null }
    capabilities = $caps
}

function Invoke-ProbeSession {
    $response = & $cli session @args -Json | ConvertFrom-Json
    if (!$response.ok) { throw $response.error }
    $response
}

$temp = Join-Path ([IO.Path]::GetTempPath()) "AgentArt-Doctor-$([guid]::NewGuid().ToString('N'))"
try {
    $result.code = 'invalid_argument'
    foreach ($key in $Options.Keys) {
        if ($key -notin 'Command','Json','BlenderPath' -and $key -notin [System.Management.Automation.PSCmdlet]::CommonParameters) {
            throw "Unexpected parameter '$key' for doctor."
        }
    }
    $result.code = 'blender_unavailable'
    $runtime = Get-AgentArtRuntime $Options.BlenderPath
    $result.blender.path = $runtime.path
    $result.blender.source = $runtime.source
    $exe = & "$PSScriptRoot/blender.ps1" -BlenderPath $runtime.path
    $result.blender.available = $true
    $result.blender.version = $runtime.required

    $result.code = 'probe_failed'
    $new = Invoke-ProbeSession new Doctor -Root $temp
    $build = Invoke-ProbeSession build $new.session_path -Size 128 -BlenderPath $exe
    $status = Invoke-ProbeSession status $new.session_path
    if ($build.revision -ne 1 -or $status.current -ne 1 -or $status.dirty) { throw 'Session failed verification.' }
    $report = Get-Content -Raw -LiteralPath $status.artifacts.report | ConvertFrom-Json
    $caps.inspection = $report.geometry.triangles -gt 0 -and !$report.errors.Count
    $caps.rendering = $report.preview.size -eq 128 -and $report.preview.views.Front.file -eq 'Front.png'
    $caps.glb = $report.export.format -eq 'glb' -and $report.export.embedded_textures -eq 2
    $caps.sessions = $true
    if ($false -in $caps.Values) { throw 'Incomplete inspection, preview or GLB.' }
    $result.agentart.commit = (Get-Content -Raw -LiteralPath "$($new.session_path)/revisions/0001/Revision.json" |
        ConvertFrom-Json).environment.agentart.commit
    $result.Remove('code')
    $result.ok = $true
} catch {
    $result.error = $_.Exception.Message
} finally {
    if ([IO.Directory]::Exists($temp) -and [IO.Path]::GetDirectoryName($temp) -eq
        [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -and
        [IO.Path]::GetFileName($temp) -match '^AgentArt-Doctor-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $temp -Recurse -Force
    }
}
if ($Options.Json) {
    ConvertTo-Json -InputObject $result -Depth 6 -Compress
} else {
    "AgentArt $($result.agentart.version)  $repo  $($result.agentart.commit)"
    "PowerShell $($result.powershell)"
    "Blender $($result.blender.required)  $($result.blender.path)  $($result.blender.source)"
    if ($result.ok) { 'Verified inspection, rendering, GLB and session storage.' }
    else { "Error [$($result.code)] $($result.error)" }
}
if (!$result.ok) { exit 1 }
exit 0
