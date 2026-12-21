#Requires -Version 7.0
[CmdletBinding(DefaultParameterSetName = 'Resolve')]
param(
    [Parameter(ParameterSetName = 'Install')]
    [switch] $Install,
    [Parameter(ParameterSetName = 'Resolve')]
    [Parameter(ParameterSetName = 'Run')]
    [string] $BlenderPath,
    [Parameter(Mandatory, ParameterSetName = 'Run')]
    [string] $Script,
    [Parameter(ParameterSetName = 'Run')]
    [string[]] $ScriptArgs,
    [string] $InstallDirectory = "$PSScriptRoot/../Build/Tools/Blender"
)

$ErrorActionPreference = 'Stop'
$version = '4.5.18'
$sha256 = 'a30713554b8fe83e92114d7792a75cbc5204333b6edd886852c82195572a6c34'
$name = "blender-$version-windows-x64"
$tools = [IO.Path]::GetFullPath($InstallDirectory)

if (-not $BlenderPath) {
    $BlenderPath = Join-Path $tools "$name/blender.exe"
}
if ($Install -and -not (Test-Path -LiteralPath $BlenderPath -PathType Leaf)) {
    if (-not $IsWindows -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
        throw "Automatic Blender installation requires Windows x64. Supply Blender $version with -BlenderPath."
    }
    [void][IO.Directory]::CreateDirectory($tools)
    $archive = Join-Path $tools "$name.zip"
    try {
        Write-Host "Downloading $name.zip..."
        Invoke-WebRequest -Uri "https://download.blender.org/release/Blender4.5/$name.zip" -OutFile $archive
        $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash
        if ($hash -ne $sha256) {
            throw "SHA-256 mismatch for $name.zip. Expected $sha256, got $hash."
        }
        [IO.Compression.ZipFile]::ExtractToDirectory($archive, $tools)
    }
    finally {
        [IO.File]::Delete($archive)
    }
}
if (-not (Test-Path -LiteralPath $BlenderPath -PathType Leaf)) {
    throw "Missing Blender $version at '$BlenderPath'. Run '$PSCommandPath' with -Install -InstallDirectory '$tools' or supply -BlenderPath."
}
$blender = (Resolve-Path -LiteralPath $BlenderPath).Path
$report = & $blender --version
if ($LASTEXITCODE -ne 0 -or $report[0] -cne "Blender $version LTS") {
    throw "Expected Blender $version LTS at '$blender', got '$($report[0])' (exit code $LASTEXITCODE)."
}
if ($PSCmdlet.ParameterSetName -eq 'Run') {
    $entry = (Resolve-Path -LiteralPath $Script).Path
    $bootstrap = Join-Path $PSScriptRoot 'run.py'
    & $blender --background --quiet --factory-startup --python-exit-code 1 --python $bootstrap -- $entry @ScriptArgs
    if ($LASTEXITCODE -ne 0) {
        throw "AgentArt failed for '$entry' with arguments '$ScriptArgs' (exit code $LASTEXITCODE)."
    }
}
else {
    return $blender
}
