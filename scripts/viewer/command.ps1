# Start the preview independently of the calling terminal. Only the first line
# of stdout is the startup handshake, after the snapshot and listener are ready.
param($Options)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/../sessions/storage.ps1"
$process = $null
try {
    foreach ($key in $Options.Keys) {
        if ($key -notin 'Command','Target','Revision','Json' -and
            $key -notin [System.Management.Automation.PSCmdlet]::CommonParameters) {
            Stop-Session invalid_argument "Unexpected argument '$key' for view."
        }
    }
    $target = Get-LocalPath $Options.Target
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
    $ready.Result | ConvertFrom-Json -AsHashtable -ErrorAction Stop
} catch {
    if ($process -and !$process.HasExited) { $process.Kill() }
    $code = $_.Exception.Data['code']
    if (!$code) { $code = 'viewer_unavailable' }
    [ordered]@{ ok = $false; command = 'view'; code = $code; error = $_.Exception.Message }
} finally {
    if ($process) { $process.Dispose() }
}
