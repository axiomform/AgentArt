#Requires -Version 7.0
[CmdletBinding()]
param([string] $BlenderPath, [string] $AgentMMORoot)

$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot 'blender.ps1'
$test = Join-Path $PSScriptRoot '../tests/build.py'
$root = Join-Path $PSScriptRoot '../Build/Verification'
foreach ($check in 'geometry', 'primitives', 'paths', 'inspection') {
    & $launcher -BlenderPath $BlenderPath -Script (Join-Path $PSScriptRoot "../tests/test_$check.py")
}
$first, $second = 'First', 'Second' | ForEach-Object {
    [IO.Directory]::CreateDirectory((Join-Path $root $_)).FullName
}
foreach ($output in $first, $second) {
    & $launcher -BlenderPath $BlenderPath -Script $test -ScriptArgs $output
}
# Compare the standalone FBX against the same recipe exported after preview and GLB.
& $launcher -BlenderPath $BlenderPath -Script (Join-Path $PSScriptRoot '../examples/luminous_plume.py') -ScriptArgs $first
& $launcher -BlenderPath $BlenderPath -Script (Join-Path $PSScriptRoot '../tests/test_channels.py') -ScriptArgs $second
foreach ($name in 'Post', 'Hinge', 'Arm', 'Pulley', 'LuminousPlume') {
    $suffixes = '.fbx', 'BaseColor.png', 'MetallicSmoothness.png'
    if ($name -eq 'LuminousPlume') { $suffixes += 'Emission.png' }
    foreach ($suffix in $suffixes) {
        $file = $name + $suffix
        $a = Get-FileHash -LiteralPath (Join-Path $first $file)
        $b = Get-FileHash -LiteralPath (Join-Path $second $file)
        if ($a.Hash -ne $b.Hash) {
            throw "Export mismatch for '$file': $($a.Hash) vs $($b.Hash)."
        }
    }
}
Write-Host 'Verified static and skinned FBX and texture exports.'
$glb = Join-Path $root 'GLB'
& $launcher -BlenderPath $BlenderPath -Script (Join-Path $PSScriptRoot '../tests/test_glb.py') -ScriptArgs $glb
foreach ($file in 'Arm.fbx', 'ArmBaseColor.png', 'ArmMetallicSmoothness.png') {
    if ((Get-FileHash -LiteralPath (Join-Path $glb $file)).Hash -ne
        (Get-FileHash -LiteralPath (Join-Path $first $file)).Hash) {
        throw "GLB export changed subsequent FBX output '$file'."
    }
}
& $launcher -BlenderPath $BlenderPath -Script (Join-Path $PSScriptRoot '../tests/test_examples.py') `
    -ScriptArgs (Join-Path $root 'Examples')
& $launcher -BlenderPath $BlenderPath -Script (Join-Path $PSScriptRoot '../tests/test_rendering.py') `
    -ScriptArgs (Join-Path $root 'Preview')
$command = Join-Path $PSScriptRoot 'agentart.ps1'
$output = Join-Path $root 'Command'
& $command preview $test -Entry arm -BlenderPath $BlenderPath -OutputDirectory $output -Size 128 -Glb
$report = Get-Content -LiteralPath (Join-Path $output 'Report.json') -Raw | ConvertFrom-Json
if ($report.name -ne 'build-arm' -or $report.rigging.sockets.Grip.parent -ne 'Hand.L' -or
    $report.schema_version -ne 2 -or !$report.export.bind_pose_snapshot -or $report.export.skinned -or
    $report.artifacts.glb -ne 'Model.glb' -or $report.artifacts.preview -ne 'Preview.png' -or
    $report.export.bytes -ne (Get-Item -LiteralPath (Join-Path $output 'Model.glb')).Length -or
    $report.preview.size -ne 128 -or -not (Test-Path -LiteralPath (Join-Path $output 'Preview.png'))) {
    throw "Unexpected preview for the arm recipe in '$output'."
}
foreach ($action in 'inspect', 'export') {
    $output = Join-Path $root "Command $action"
    $options = if ($action -eq 'export') { @{ Format = 'glb' } } else { @{} }
    & $command $action $test -Entry post -BlenderPath $BlenderPath -OutputDirectory $output @options
    $report = Get-Content -LiteralPath (Join-Path $output 'Report.json') -Raw | ConvertFrom-Json
    if ($report.name -ne 'build-post' -or $report.errors.Count -or $report.preview -or
        $report.geometry.triangles -ne 32 -or $report.rigging.mounts.Top[1][3] -ne 1) {
        throw "Unexpected $action report for the post recipe."
    }
    if ($action -eq 'inspect' -and ($report.export -or $report.artifacts.glb)) {
        throw 'Inspection unexpectedly exported a model.'
    }
    if ($action -eq 'export' -and ($report.export.triangles -ne 32 -or $report.export.embedded_textures -ne 2 -or
        $report.artifacts.glb -ne 'Model.glb' -or !(Test-Path -LiteralPath (Join-Path $output 'Model.glb')))) {
        throw 'Missing or incomplete GLB for the post recipe.'
    }
}
Write-Host 'Verified recipe inspection, export and combined preview commands.'
& "$PSScriptRoot/../tests/test_setup.ps1" -BlenderPath $BlenderPath
& "$PSScriptRoot/../tests/test_sessions.ps1" -BlenderPath $BlenderPath
& "$PSScriptRoot/../tests/test_viewer.ps1" -BlenderPath $BlenderPath
if ($AgentMMORoot) {
    & "$PSScriptRoot/../tests/test_session_host.ps1" -BlenderPath $BlenderPath -AgentMMORoot $AgentMMORoot
}
