#Requires -Version 7.0
[CmdletBinding()]
param([string] $BlenderPath)

$ErrorActionPreference = 'Stop'
$launcher = Join-Path $PSScriptRoot 'blender.ps1'
$test = Join-Path $PSScriptRoot '../tests/build.py'
$root = Join-Path $PSScriptRoot '../Build/Verification'
& $launcher -BlenderPath $BlenderPath -Script (Join-Path $PSScriptRoot '../tests/test_inspection.py')
$first, $second = 'First', 'Second' | ForEach-Object {
    [IO.Directory]::CreateDirectory((Join-Path $root $_)).FullName
}
foreach ($output in $first, $second) {
    & $launcher -BlenderPath $BlenderPath -Script $test -ScriptArgs $output
}
foreach ($name in 'Post', 'Hinge', 'Arm') {
    foreach ($suffix in '.fbx', 'BaseColor.png', 'MetallicSmoothness.png') {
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
& $launcher -BlenderPath $BlenderPath -Script (Join-Path $PSScriptRoot '../tests/test_rendering.py') `
    -ScriptArgs (Join-Path $root 'Preview')
$output = Join-Path $root 'Command'
& (Join-Path $PSScriptRoot 'agentart.ps1') preview $test -Entry arm -BlenderPath $BlenderPath `
    -OutputDirectory $output -Size 128
$report = Get-Content -LiteralPath (Join-Path $output 'Report.json') -Raw | ConvertFrom-Json
if ($report.name -ne 'build-arm' -or $report.rigging.sockets.Grip.parent -ne 'Hand.L' -or
    $report.preview.size -ne 128 -or -not (Test-Path -LiteralPath (Join-Path $output 'Preview.png'))) {
    throw "Unexpected preview for the arm recipe in '$output'."
}
