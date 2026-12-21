#Requires -Version 7.0
<#
.SYNOPSIS
Prepare this checkout and install the agentart command and Codex skill for the current user.
.EXAMPLE
./scripts/setup.ps1 -BlenderPath 'D:/Tools/Blender/blender.exe'
.EXAMPLE
./scripts/setup.ps1 -Local
#>
[CmdletBinding()]
param(
    [string] $BlenderPath,
    [switch] $Local,
    [switch] $NoSkill,
    [string] $BinDirectory
)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/runtime.ps1"
$cli = Join-Path $PSScriptRoot 'agentart.ps1'
if ($Local -and $BinDirectory) { throw 'Use -Local or -BinDirectory.' }

# Bind the command to one checkout, even when invoked from a different project.
# Keep the arguments in PowerShell so spaces, Unicode and named switches survive.
if (!$Local) {
    $bin = if ($BinDirectory) {
        $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($BinDirectory)
    } else {
        Join-Path $HOME '.local/bin'
    }
    $shim = Join-Path $bin 'agentart.ps1'
    $wrapper = @"
#Requires -Version 7.0
# AgentArt user launcher
`$ErrorActionPreference = 'Stop'
& '$($cli.Replace("'", "''"))' @args
exit `$LASTEXITCODE
"@
    if (Test-Path -LiteralPath $shim) {
        if (![IO.File]::Exists($shim) -or [IO.File]::ReadAllText($shim) -cne $wrapper) {
            throw "Another launcher exists at '$shim'. Keep it with -Local or choose -BinDirectory."
        }
    }
    if (!$BinDirectory) {
        $other = Get-Command agentart -ErrorAction Ignore
        if ($other -and $other.Source -ne $shim) { throw "Another agentart command is active at '$($other.Source)'. Use -Local." }
    }
    if (!$NoSkill) {
        $codexHome = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
        $skill = Join-Path $codexHome 'skills/agentart'
        $source = [IO.Path]::GetFullPath("$PSScriptRoot/../.agents/skills/agentart")
        if (![IO.File]::Exists("$source/SKILL.md")) { throw "Missing AgentArt skill in '$source'." }
        $existing = Get-Item -LiteralPath $skill -Force -ErrorAction Ignore
        if ($existing -and (!$existing.LinkType -or $existing.Target -ne $source)) {
            throw "Another skill exists at '$skill'. Use -NoSkill to leave it alone."
        }
    }
}

$runtime = Get-AgentArtRuntime $BlenderPath
if ($runtime.source -eq 'checkout' -and ![IO.File]::Exists($runtime.path)) {
    $runtime.path = & "$PSScriptRoot/blender.ps1" -Install
}
$probe = & $cli doctor -BlenderPath $runtime.path -Json | ConvertFrom-Json
if (!$probe.ok) { throw $probe.error }
if ($BlenderPath) {
    [void][IO.Directory]::CreateDirectory($AgentArtBuild)
    [IO.File]::WriteAllText($AgentArtBlenderConfig, $runtime.path)
}
Write-Host "Verified Blender $($probe.blender.version) at '$($runtime.path)' and built a test model."
if ($Local) { return }

[void][IO.Directory]::CreateDirectory($bin)
if (![IO.File]::Exists($shim)) {
    $stream = [IO.File]::Open($shim, 'CreateNew', 'Write')
    try { $stream.Write([Text.Encoding]::UTF8.GetBytes($wrapper)) }
    finally { $stream.Dispose() }
}
if (!$BinDirectory) {
    $separator = [IO.Path]::PathSeparator
    if ($IsWindows) {
        $userPath = [string][Environment]::GetEnvironmentVariable('Path', 'User')
        if ($bin -notin $userPath.Split($separator)) {
            [Environment]::SetEnvironmentVariable('Path', "$userPath$separator$bin".TrimStart($separator), 'User')
            Write-Host 'Restart existing terminals to pick up the user PATH.'
        }
    }
    if ($bin -notin $env:PATH.Split($separator)) { $env:PATH += "$separator$bin" }
}
Write-Host "Installed '$shim' for '$cli'."
if (!$NoSkill) {
    if (!$existing) {
        # A junction follows updates in the trusted checkout and needs no Windows symlink privilege.
        [void][IO.Directory]::CreateDirectory((Split-Path -Parent $skill))
        $type = if ($IsWindows) { 'Junction' } else { 'SymbolicLink' }
        [void](New-Item -ItemType $type -Path $skill -Target $source)
    }
    Write-Host "Linked the AgentArt skill at '$skill'."
}
