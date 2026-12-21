#Requires -Version 7.0
<#
.SYNOPSIS
Manage creative sessions, build recipes or view a finished model.
.EXAMPLE
./scripts/agentart.ps1 doctor -Json
.EXAMPLE
./scripts/agentart.ps1 session new CrystalSword -Brief 'A blue crystal sword' -Json
.EXAMPLE
./scripts/agentart.ps1 inspect ./tests/build.py -Entry post
.EXAMPLE
./scripts/agentart.ps1 export ./tests/build.py -Entry post -Format glb
.EXAMPLE
./scripts/agentart.ps1 preview ./tests/build.py -Entry hinge -Glb -OutputDirectory ./Build/Hinge
.EXAMPLE
./scripts/agentart.ps1 view ./Build/Hinge -Json
.EXAMPLE
./scripts/agentart.ps1 view $sessionPath -Json
.EXAMPLE
./scripts/agentart.ps1 view $sessionPath -Revision 1 -Json
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet('doctor', 'inspect', 'export', 'preview', 'session', 'view')]
    [string] $Command,
    [Parameter(Position = 1)]
    [string] $Target,
    [Parameter(Position = 2)]
    [string] $SessionPath,
    [Parameter(Position = 3)]
    [string] $First,
    [Parameter(Position = 4)]
    [string] $Second,
    [string] $Recipe,
    [string] $Entry = 'build',
    [string] $ImportRoot,
    [string] $OutputDirectory,
    [string] $Format,
    [switch] $Glb,
    [string] $Layout = 'standard',
    [string] $Size = '512',
    [string] $FrameFrom,
    [string] $Variant,
    [switch] $Clay,
    [string] $BlenderPath,
    [string] $Root,
    [string] $Brief,
    [string] $Message,
    [string] $Revision,
    [switch] $Reframe,
    [switch] $DefaultMaterial,
    [switch] $Backup,
    [switch] $Json,
    [Parameter(ValueFromRemainingArguments)]
    [string[]] $Unexpected
)

$ErrorActionPreference = 'Stop'
if ($Command -eq 'doctor') {
    & "$PSScriptRoot/doctor.ps1" $PSBoundParameters
    exit $LASTEXITCODE
}
if ($Command -eq 'view') {
    $result = & "$PSScriptRoot/viewer/command.ps1" $PSBoundParameters
    if ($Json) { ConvertTo-Json -InputObject $result -Depth 8 -Compress }
    elseif ($result.ok) { $result.url }
    else { "Error [$($result.code)] $($result.error)" }
    if (!$result.ok) { exit 1 }
    exit 0
}
if ($Command -eq 'session') {
    $result = & "$PSScriptRoot/sessions/command.ps1" $Target.ToLowerInvariant() $PSBoundParameters
    if ($Json) {
        ConvertTo-Json -InputObject $result -Depth 50 -Compress
    } else {
        & "$PSScriptRoot/sessions/display.ps1" $result
    }
    if (!$result.ok) { exit 1 }
    exit 0
}

if ($Unexpected) { throw "Unexpected arguments: $Unexpected." }
foreach ($parameter in 'SessionPath','First','Second','Root','Brief','Message','Revision','Reframe','DefaultMaterial','Backup','Json') {
    if ($PSBoundParameters.ContainsKey($parameter)) { throw "Unexpected parameter '$parameter' for $Command." }
}
if ($Target -and !$Recipe) { $Recipe = $Target }
elseif (!$Recipe -or $Target) { throw 'Specify one recipe.' }
if ($Format -and $Format -ne 'glb') { throw 'Expected -Format glb.' }
if ($Layout -notin 'standard', 'overview' -or [int]$Size -lt 128 -or [int]$Size -gt 2048) {
    throw 'Expected standard or overview and a view size between 128 and 2048.'
}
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
    $arguments += '--size', [int]$Size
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
