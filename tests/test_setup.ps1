#Requires -Version 7.0
param([string] $BlenderPath)

$ErrorActionPreference = 'Stop'
$engine = (Resolve-Path "$PSScriptRoot/..").Path
$exe = & "$engine/scripts/blender.ps1" -BlenderPath $BlenderPath
$temp = Join-Path ([IO.Path]::GetTempPath()) "AgentArt-Setup-$([guid]::NewGuid().ToString('N'))"
$oldPath = $env:PATH

function Test-SetupFailure([scriptblock] $Action, $Expected) {
    try { & $Action } catch {
        if ($_.Exception.Message.Contains($Expected)) { return }
        throw
    }
    throw "Expected setup failure containing '$Expected'."
}

try {
    # Test a portable checkout without Git, user installation or network access.
    $repo = [IO.Directory]::CreateDirectory("$temp/构建 'A'").FullName
    $bin = Join-Path $temp 'Test Bin'
    $cwd = [IO.Directory]::CreateDirectory("$temp/empty").FullName
    Copy-Item -LiteralPath "$engine/scripts","$engine/src" -Destination $repo -Recurse
    $setup = Join-Path $repo 'scripts/setup.ps1'
    $cli = Join-Path $repo 'scripts/agentart.ps1'
    $config = Join-Path $repo 'Build/BlenderPath.txt'
    $missing = & $cli doctor -Json | ConvertFrom-Json
    if (!$LASTEXITCODE -or $missing.ok -or $missing.code -ne 'blender_unavailable' -or
        $missing.blender.source -ne 'checkout') { throw 'Missing runtime was not diagnosed.' }

    & $setup -Local -BlenderPath $exe
    if ($oldPath -ne $env:PATH -or [IO.File]::ReadAllText($config) -ne $exe) { throw 'Local setup failed.' }
    Test-SetupFailure { & $setup -Local -BlenderPath (Get-Process -Id $PID).Path } 'Expected Blender'
    if ([IO.File]::ReadAllText($config) -ne $exe) { throw 'Bad runtime replaced working configuration.' }
    Test-SetupFailure { & "$repo/scripts/blender.ps1" -InstallDirectory $temp } 'Missing Blender'

    & $setup -BinDirectory $bin
    & $setup -BinDirectory $bin
    $env:PATH = "$bin$([IO.Path]::PathSeparator)$oldPath"
    Push-Location -LiteralPath $cwd
    try {
        $doctor = & pwsh -NoProfile -Command 'agentart doctor -Json' | ConvertFrom-Json
        if ($LASTEXITCODE -or !$doctor.ok -or $doctor.agentart.repository -ne $repo -or
            $doctor.blender.source -ne 'configured' -or $doctor.blender.path -ne $exe -or
            !$doctor.capabilities.glb -or !$doctor.capabilities.rendering -or
            !$doctor.capabilities.inspection -or !$doctor.capabilities.sessions) { throw 'Incomplete doctor probe.' }
        $wrong = agentart doctor -BlenderPath './missing.exe' -Json | ConvertFrom-Json
        if (!$LASTEXITCODE -or $wrong.ok -or $wrong.blender.source -ne 'explicit') { throw 'Ignored explicit override.' }
        $status = agentart session status './未知 模型' -Json | ConvertFrom-Json
        if (!$LASTEXITCODE -or $status.code -ne 'not_found') { throw 'Lost session exit code.' }
        if ([IO.Directory]::GetFileSystemEntries($cwd).Length) { throw 'Files leaked into the caller directory.' }
    } finally { Pop-Location }
    [IO.File]::WriteAllText("$bin/agentart.ps1", '# existing user script')
    Test-SetupFailure { & $setup -BinDirectory $bin } 'Another launcher'
    if ([IO.File]::ReadAllText("$bin/agentart.ps1") -ne '# existing user script') { throw 'Overwrote a user file.' }
    Write-Host 'Verified setup, isolated Blender resolution, doctor, repeated installs and command forwarding.'
} finally {
    $env:PATH = $oldPath
    if ([IO.Directory]::Exists($temp) -and [IO.Path]::GetDirectoryName($temp) -eq
        [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -and
        [IO.Path]::GetFileName($temp) -match '^AgentArt-Setup-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $temp -Force -Recurse
    }
}
