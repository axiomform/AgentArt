#Requires -Version 7.0
param([string] $BlenderPath)

$ErrorActionPreference = 'Stop'
$engine = (Resolve-Path "$PSScriptRoot/..").Path
$exe = & "$engine/scripts/blender.ps1" -BlenderPath $BlenderPath
$temp = Join-Path ([IO.Path]::GetTempPath()) "AgentArt-Setup-$([guid]::NewGuid().ToString('N'))"
$oldPath = $env:PATH
$oldCodexHome = $env:CODEX_HOME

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
    $env:CODEX_HOME = Join-Path $temp 'Test Codex'
    $skill = Join-Path $env:CODEX_HOME 'skills/agentart'
    Copy-Item -LiteralPath "$engine/scripts","$engine/src","$engine/.agents" -Destination $repo -Recurse
    $viewer = [IO.Directory]::CreateDirectory("$repo/viewer").FullName
    Copy-Item -LiteralPath "$engine/viewer/index.html","$engine/viewer/style.css","$engine/viewer/dist" -Destination $viewer -Recurse
    $setup = Join-Path $repo 'scripts/setup.ps1'
    $cli = Join-Path $repo 'scripts/agentart.ps1'
    $config = Join-Path $repo 'Build/BlenderPath.txt'
    $missing = & $cli doctor -Json | ConvertFrom-Json
    if (!$LASTEXITCODE -or $missing.ok -or $missing.code -ne 'blender_unavailable' -or
        $missing.blender.source -ne 'checkout') { throw 'Missing runtime was not diagnosed.' }

    & $setup -Local -BlenderPath $exe
    if ($oldPath -ne $env:PATH -or [IO.File]::ReadAllText($config) -ne $exe) { throw 'Local setup failed.' }
    if (Test-Path -LiteralPath $skill) { throw 'Local setup installed a user skill.' }
    Test-SetupFailure { & $setup -Local -BlenderPath (Get-Process -Id $PID).Path } 'Expected Blender'
    if ([IO.File]::ReadAllText($config) -ne $exe) { throw 'Bad runtime replaced working configuration.' }
    Test-SetupFailure { & "$repo/scripts/blender.ps1" -InstallDirectory $temp } 'Missing Blender'

    [void][IO.Directory]::CreateDirectory($skill)
    Test-SetupFailure { & $setup -BinDirectory $bin } 'Another skill'
    if (Test-Path -LiteralPath $bin) { throw 'Skill conflict left a partial installation.' }
    & $setup -BinDirectory $bin -NoSkill
    if ([IO.Directory]::GetFileSystemEntries($skill).Length) { throw 'Modified a user skill.' }
    [IO.Directory]::Delete($skill)
    & $setup -BinDirectory $bin
    & $setup -BinDirectory $bin
    $instructions = Get-Content -LiteralPath "$skill/SKILL.md" -Raw
    foreach ($link in [regex]::Matches($instructions, '\]\((references/[^)]+)\)')) {
        if (![IO.File]::Exists((Join-Path $skill $link.Groups[1].Value))) { throw "Broken skill link $link." }
    }
    $env:PATH = "$bin$([IO.Path]::PathSeparator)$oldPath"
    Push-Location -LiteralPath $cwd
    try {
        $doctor = & pwsh -NoProfile -Command 'agentart doctor -Json' | ConvertFrom-Json
        if ($LASTEXITCODE -or !$doctor.ok -or $doctor.agentart.repository -ne $repo -or
            [IO.File]::ReadAllText($doctor.agentart.skill) -cne $instructions -or
            $doctor.blender.source -ne 'configured' -or $doctor.blender.path -ne $exe -or
            !$doctor.capabilities.glb -or !$doctor.capabilities.rendering -or
            !$doctor.capabilities.inspection -or !$doctor.capabilities.sessions) { throw 'Incomplete doctor probe.' }
        $wrong = agentart doctor -BlenderPath './missing.exe' -Json | ConvertFrom-Json
        if (!$LASTEXITCODE -or $wrong.ok -or $wrong.blender.source -ne 'explicit') { throw 'Ignored explicit override.' }
        $status = agentart session status './未知 模型' -Json | ConvertFrom-Json
        if (!$LASTEXITCODE -or $status.code -ne 'not_found') { throw 'Lost session exit code.' }
        $output = Join-Path $temp '模型 GLB'
        $null = agentart export "$engine/tests/build.py" -Entry post -OutputDirectory $output
        $preview = agentart view $output -Json | ConvertFrom-Json
        if ($LASTEXITCODE -or !$preview.ok) { throw "Viewer launch failed: $($preview.error)" }
        try {
            $meta = Invoke-RestMethod -Uri "$($preview.url)model.json" -NoProxy -TimeoutSec 5
            if ($meta.preview -or $meta.triangles -ne 32) { throw 'Incorrect export-only preview.' }
        } finally { Stop-Process -Id $preview.process_id }
        if ([IO.Directory]::GetFileSystemEntries($cwd).Length) { throw 'Files leaked into the caller directory.' }
    } finally { Pop-Location }
    [IO.File]::WriteAllText("$bin/agentart.ps1", '# existing user script')
    Test-SetupFailure { & $setup -BinDirectory $bin } 'Another launcher'
    if ([IO.File]::ReadAllText("$bin/agentart.ps1") -ne '# existing user script') { throw 'Overwrote a user file.' }
    Write-Host 'Verified setup, isolated Blender resolution, doctor, repeated installs and command forwarding.'
} finally {
    $env:CODEX_HOME = $oldCodexHome
    $env:PATH = $oldPath
    if ([IO.Directory]::Exists($temp) -and [IO.Path]::GetDirectoryName($temp) -eq
        [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -and
        [IO.Path]::GetFileName($temp) -match '^AgentArt-Setup-[a-f0-9]{32}$') {
        Remove-Item -LiteralPath $temp -Force -Recurse
    }
}
