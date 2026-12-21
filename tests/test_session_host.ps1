#Requires -Version 7.0
# Optional integration checks. Use this checkout's engine, never publish to the host.
param([string] $AgentMMORoot, [string] $BlenderPath)

$ErrorActionPreference = 'Stop'
$art = (Resolve-Path -LiteralPath "$AgentMMORoot/Client/Art").Path
$command = "$PSScriptRoot/../scripts/agentart.ps1"
$launcher = "$PSScriptRoot/../scripts/blender.ps1"
$root = [IO.Directory]::CreateDirectory("$PSScriptRoot/../Build/Verification/Host-$([guid]::NewGuid())").FullName

function Invoke-HostSession {
    $json = & $command session @args -Json
    if ($LASTEXITCODE) { throw $json }
    $json | ConvertFrom-Json -AsHashtable
}

$shield = Invoke-HostSession new GuardShield -Root $root -Recipe "$art/assets/guard_shield.py" -ImportRoot $art
$path = $shield.session_path
$first = Invoke-HostSession build $path -BlenderPath $BlenderPath
$source = [IO.File]::ReadAllText($shield.source)
[IO.File]::WriteAllText($shield.source, $source.Replace('WIDTH = 0.67', 'WIDTH = 0.737'))
$second = Invoke-HostSession build $path -BlenderPath $BlenderPath
$change = (Invoke-HostSession compare $path 1 2).comparison
$size = $change.geometry.dimensions
if (!$change.framing.comparable -or $first.settings.size -ne 512 -or $second.frame_from -ne 1 -or
    [math]::Abs($size.width.a - 0.670) -gt 1e-6 -or [math]::Abs($size.width.b - 0.737) -gt 1e-6 -or
    [math]::Abs($size.width.percent - 10) -gt 1e-5 -or [math]::Abs($size.height.a - 0.970) -gt 1e-6 -or
    $size.height.delta -ne 0 -or $change.geometry.triangles.a -ne 352 -or $change.geometry.triangles.delta -or
    $change.materials.textures.changed.psbase.Count) {
    throw "Unexpected shield dimensions or framing in '$path'."
}

$staff = Invoke-HostSession new Staff -Root $root -Recipe "$art/assets/player_equipment.py" -Entry staff -ImportRoot $art
$built = Invoke-HostSession build $staff.session_path -Size 256 -BlenderPath $BlenderPath
$report = Get-Content -Raw -LiteralPath $built.artifacts.report | ConvertFrom-Json
if (!$report.rigging.mounts.CastOrigin) { throw 'Missing CastOrigin on the staff.' }

$player = Invoke-HostSession new Player -Root $root -Recipe "$art/assets/player.py" -ImportRoot $art
$blue = Invoke-HostSession build $player.session_path -Variant BlueBaseColor -Size 256 -BlenderPath $BlenderPath
$green = Invoke-HostSession build $player.session_path -Variant GreenBaseColor -BlenderPath $BlenderPath
$change = (Invoke-HostSession compare $player.session_path 1 2).comparison
if (!$change.framing.comparable -or !$change.source_equal -or !$change.export.bind_pose_snapshot.b -or
    !$change.rigging.bones.a -or $change.materials.variant.a -ne 'BlueBaseColor' -or
    $change.materials.variant.b -ne 'GreenBaseColor' -or
    $change.materials.textures.changed.psbase.Count -ne 1 -or !$change.materials.textures.changed.BaseColor -or
    (Get-FileHash -LiteralPath $blue.artifacts.preview).Hash -eq (Get-FileHash -LiteralPath $green.artifacts.preview).Hash) {
    throw 'Expected two distinct player colors on the same static bind pose.'
}

$map = Invoke-HostSession new Courtyard -Root $root -ImportRoot $art
@'
from assets import courtyard
from assets.navigation import NavigationSource

def build():
    return courtyard.build(NavigationSource("Courtyard"))
'@ | Set-Content -LiteralPath $map.source
$built = Invoke-HostSession build $map.session_path -Layout overview -Size 256 -BlenderPath $BlenderPath
$report = Get-Content -Raw -LiteralPath $built.artifacts.report | ConvertFrom-Json
if (!$report.preview.views.Top -or !$report.geometry.triangles) { throw 'Missing courtyard overview.' }
Write-Host "Verified shield, staff, player colorways and courtyard sessions at '$root'."

foreach ($asset in 'Characters/Guard','Characters/WoundedSoldier','Characters/Mayor','Characters/Farmer',
    'Equipment/GuardShield','Equipment/GuardSword','Characters/Player','Creatures/GrayWolf','Equipment/PlayerStaff',
    'Equipment/StoneStaff','Equipment/PlayerLantern','Environment/Courtyard','Environment/Brazier') {
    & $launcher -BlenderPath $BlenderPath -Script "$art/generate.py" -ScriptArgs $asset,'--check'
}
