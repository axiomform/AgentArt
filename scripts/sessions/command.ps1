#Requires -Version 7.0
param([string] $Action, $Options)

$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/storage.ps1"
. "$PSScriptRoot/workspace.ps1"
. "$PSScriptRoot/build.ps1"
. "$PSScriptRoot/versions.ps1"
. "$PSScriptRoot/compare.ps1"

$parameters = @{
    new = 'SessionPath', 'Root', 'Brief', 'Recipe', 'Entry', 'ImportRoot'
    list = 'Root'
    status = 'SessionPath'
    history = 'SessionPath'
    build = 'SessionPath', 'Message', 'Layout', 'Size', 'FrameFrom', 'Reframe', 'Clay', 'Variant',
            'DefaultMaterial', 'ImportRoot', 'BlenderPath'
    restore = 'SessionPath', 'First', 'Revision', 'Backup'
    compare = 'SessionPath', 'First', 'Second'
    save = 'SessionPath', 'Revision', 'OutputDirectory'
}
$result = [ordered]@{ ok = $true; command = $Action }
$lock = $null
try {
    if (!$parameters.ContainsKey($Action)) {
        Stop-Session invalid_argument "Expected a session command: $($parameters.Keys -join ', ')."
    }
    if ($Action -notin 'new', 'list') {
        $result.session_path = $Options.SessionPath
        $path = Get-LocalPath $Options.SessionPath
        $result.session_path = $path
    }
    if ($Options.Unexpected) { Stop-Session invalid_argument "Unexpected arguments: $($Options.Unexpected)." }
    foreach ($key in $Options.Keys) {
        if ($key -notin 'Command','Target','Json' -and $key -notin $parameters[$Action] -and
            $key -notin [System.Management.Automation.PSCmdlet]::CommonParameters) {
            Stop-Session invalid_argument "Unexpected argument '$key' for session $Action."
        }
    }
    if ($Action -eq 'new') {
        $result += New-CreativeSession $Options.SessionPath $Options
    } elseif ($Action -eq 'list') {
        $result += Get-SessionList $Options.Root
    } else {
        if (![IO.File]::Exists((Join-Path $path 'Session.json'))) {
            Stop-Session not_found "No session at '$path'."
        }
        $write = $Action -in 'build', 'restore', 'compare'
        if ($write) { $lock = Enter-SessionLock $path }
        $state = Read-Session $path
        if ($write) { $result.recovery = @(Repair-Session $path $state) }
        switch ($Action) {
            status { $result += Get-SessionStatus $path $state }
            history { $result += Get-SessionHistory $path $state }
            build { Invoke-SessionBuild $path $state $Options $result }
            restore {
                if ($Options.Revision -and $Options.First) { Stop-Session invalid_argument 'Specify one revision.' }
                $number = if ($Options.First) { $Options.First } else { $Options.Revision }
                $result += Restore-Revision $path $state $number $Options.Backup
            }
            compare { $result += Compare-Revisions $path $state $Options.First $Options.Second }
            save {
                $saved = Save-Revision $path $state $Options.Revision $Options.OutputDirectory
                $result.source_session_path = $path
                $result.Remove('session_path')
                $result += $saved
            }
        }
    }
} catch {
    $result.ok = $false
    $result.code = $_.Exception.Data['code']
    if (!$result.code) { $result.code = 'session_error' }
    $result.error = $_.Exception.Message
} finally {
    if ($lock) { $lock.Dispose() }
}
$result
