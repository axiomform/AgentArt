#Requires -Version 7.0
[CmdletBinding()]
param([string] $BlenderPath)

$ErrorActionPreference = 'Stop'
$test = Join-Path $PSScriptRoot '../tests/build.py'
$root = Join-Path $PSScriptRoot '../Build/Verification'
$first, $second = 'First', 'Second' | ForEach-Object {
    [IO.Directory]::CreateDirectory((Join-Path $root $_)).FullName
}
foreach ($output in $first, $second) {
    & (Join-Path $PSScriptRoot 'blender.ps1') -BlenderPath $BlenderPath -Script $test -ScriptArgs $output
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
