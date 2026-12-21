# Start the preview independently of the calling terminal. Only the first line
# of stdout is the startup handshake, after the snapshot and listener are ready.
param($Options)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/../sessions/storage.ps1"

function Get-ViewerKey($Path, $Id) {
    # A copied workspace, a different checkout or a rebuilt viewer gets a
    # separate listener. Changes to the model itself keep the same URL.
    $identity = "$PSScriptRoot|$Path|$Id"
    if ($IsWindows) { $identity = $identity.ToUpperInvariant() }
    foreach ($file in 'server.ps1','live.ps1','model.ps1','../../viewer/index.html',
        '../../viewer/style.css','../../viewer/dist/viewer.js.gz') {
        $identity += '|' + [IO.File]::GetLastWriteTimeUtc((Join-Path $PSScriptRoot $file)).Ticks
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($identity))).Replace('-', '') }
    finally { $sha.Dispose() }
}

function Find-Viewer($Record, $State) {
    if (![IO.File]::Exists($Record)) { return }
    try {
        $saved = Read-JsonFile $Record
        if ($saved.url -isnot [string] -or $saved.url -cnotmatch '\Ahttp://127\.0\.0\.1:[0-9]{1,5}/[0-9a-f]{32}/\z') { return }
        if (!(Get-Process -Id $saved.process_id -ErrorAction Ignore)) { return }
        $index = Invoke-RestMethod -Uri ($saved.url + 'state.json') -NoProxy -MaximumRedirection 0 -TimeoutSec 2
        if ($index.session_id -cne $State.id -or $index.process_id -ne $saved.process_id) { return }
        [ordered]@{
            ok = $true; command = 'view'; url = $saved.url; process_id = $index.process_id
            idle_seconds = $saved.idle_seconds; name = $State.name; revision = $index.current; live = $true
        }
    } catch { return } # Expired or stale receipt. Start a new listener.
}

$process = $null
$mutex = $null
$acquired = $false
$record = $null
try {
    foreach ($key in $Options.Keys) {
        if ($key -notin 'Command','Target','Revision','Json' -and
            $key -notin [System.Management.Automation.PSCmdlet]::CommonParameters) {
            Stop-Session invalid_argument "Unexpected argument '$key' for view."
        }
    }
    $target = Get-LocalPath $Options.Target
    if (!$Options.ContainsKey('Revision') -and [IO.Directory]::Exists($target) -and
        [IO.File]::Exists((Join-Path $target 'Session.json'))) {
        Assert-PlainItem $target
        $state = Read-Session $target
        if (!$state.current) { Stop-Session not_found 'Build a successful session revision first.' }
        $key = Get-ViewerKey $target $state.id
        $cache = New-PlainDirectory (Join-Path ([IO.Path]::GetTempPath()) 'AgentArt/Viewers')
        $record = Join-Path $cache "$key.json"
        $mutex = [Threading.Mutex]::new($false, "AgentArtViewer-$key")
        try { $acquired = $mutex.WaitOne(22000) }
        catch [Threading.AbandonedMutexException] { $acquired = $true }
        if (!$acquired) { throw 'Timed out waiting for the session viewer.' }
        $existing = Find-Viewer $record $state
        if ($existing) {
            # A fresh CLI invocation must still diagnose a damaged snapshot.
            [void](Read-Revision $target (Read-Session $target) $existing.revision)
            return $existing
        }
    }
    $exe = if ($IsWindows) { 'pwsh.exe' } else { 'pwsh' }
    $start = [Diagnostics.ProcessStartInfo]::new((Join-Path $PSHOME $exe))
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.WorkingDirectory = $PSScriptRoot
    $start.RedirectStandardInput = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.StandardOutputEncoding = [Text.Encoding]::UTF8
    foreach ($arg in '-NoLogo','-NoProfile','-NonInteractive','-File',"$PSScriptRoot/server.ps1",$target) {
        $start.ArgumentList.Add($arg)
    }
    if ($Options.ContainsKey('Revision')) {
        $start.ArgumentList.Add([string](Get-RevisionNumber $Options.Revision))
    }
    $process = [Diagnostics.Process]::Start($start)
    $process.StandardInput.Close()
    $ready = $process.StandardOutput.ReadLineAsync()
    if (!$ready.Wait(20000)) { throw 'Timed out starting the local viewer.' }
    if (!$ready.Result) { throw "Viewer startup failed. $($process.StandardError.ReadToEnd())" }
    $result = $ready.Result | ConvertFrom-Json -AsHashtable -ErrorAction Stop
    if ($result.ok -and $result.live -and $record) {
        Write-JsonFile $record @{ url = $result.url; process_id = $result.process_id; idle_seconds = $result.idle_seconds }
    }
    $result
} catch {
    if ($process -and !$process.HasExited) { $process.Kill() }
    $code = $_.Exception.Data['code']
    if (!$code) { $code = 'viewer_unavailable' }
    [ordered]@{ ok = $false; command = 'view'; code = $code; error = $_.Exception.Message }
} finally {
    if ($process) { $process.Dispose() }
    if ($acquired) { $mutex.ReleaseMutex() }
    if ($mutex) { $mutex.Dispose() }
}
