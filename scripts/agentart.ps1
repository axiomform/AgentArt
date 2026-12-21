#Requires -Version 7.0
<#
.SYNOPSIS
Inspect, export or preview a Python recipe with the pinned Blender runtime.
.EXAMPLE
./scripts/agentart.ps1 inspect ./tests/build.py -Entry post
.EXAMPLE
./scripts/agentart.ps1 export ./tests/build.py -Entry post -Format glb
.EXAMPLE
./scripts/agentart.ps1 preview ./tests/build.py -Entry hinge -Glb -OutputDirectory ./Build/Hinge
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet('inspect', 'export', 'preview')]
    [string] $Command,
    [Parameter(Mandatory, Position = 1)]
    [string] $Recipe,
    [string] $Entry = 'build',
    [string] $ImportRoot,
    [string] $OutputDirectory,
    [ValidateSet('glb')]
    [string] $Format,
    [switch] $Glb,
    [ValidateSet('standard', 'overview')]
    [string] $Layout = 'standard',
    [ValidateRange(128, 2048)]
    [int] $Size = 512,
    [string] $FrameFrom,
    [string] $Variant,
    [switch] $Clay,
    [string] $BlenderPath
)

$ErrorActionPreference = 'Stop'
$arguments = @(
    $Command.ToLowerInvariant()
    (Resolve-Path -LiteralPath $Recipe).Path
    '--entry', $Entry
)
if ($Format) {
    $arguments += '--format', $Format.ToLowerInvariant()
}
if ($Glb) {
    $arguments += '--glb'
}
if ($PSBoundParameters.ContainsKey('Layout')) {
    $arguments += '--layout', $Layout.ToLowerInvariant()
}
if ($PSBoundParameters.ContainsKey('Size')) {
    $arguments += '--size', $Size
}
if ($ImportRoot) {
    $arguments += '--import-root', (Resolve-Path -LiteralPath $ImportRoot).Path
}
if ($OutputDirectory) {
    $arguments += '--output', $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputDirectory)
}
if ($FrameFrom) {
    $arguments += '--frame-from', (Resolve-Path -LiteralPath $FrameFrom).Path
}
if ($Variant) {
    $arguments += '--variant', $Variant
}
if ($Clay) {
    $arguments += '--clay'
}
& (Join-Path $PSScriptRoot 'blender.ps1') -BlenderPath $BlenderPath `
    -Script (Join-Path $PSScriptRoot 'cli.py') -ScriptArgs $arguments
