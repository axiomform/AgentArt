# Only committed session entries have HTTP routes. Never expose working files,
# absolute paths, attempt logs or raw exception messages to the page.
function Update-ViewerSession($Live) {
    Assert-PlainItem $Live.path
    $hash = Get-ContentHash (Join-Path $Live.path 'Session.json')
    if ($Live.hash -ceq $hash) { return }
    $state = Read-Session $Live.path
    if ($state.id -cne $Live.id -or !$state.current) { Stop-Session invalid_session 'Session changed.' }

    $history = [ordered]@{}
    foreach ($item in $state.revisions) {
        $number = $item.number
        $known = $Live.history["$number"]
        if ($known) {
            if ($known.sha256 -cne $item.sha256) { Stop-Session corrupt_revision 'A committed revision changed.' }
            $history["$number"] = $known
            continue
        }
        $entry = [ordered]@{ number = $number }
        try {
            $revision = Read-Revision $Live.path $state $number -ManifestOnly
            $entry.message = [string]$revision.message
            $entry.parent = if ($revision.parent -is [long]) { $revision.parent }
            $entry.created_utc = $revision.created_utc
        } catch {
            $entry.unavailable = $true
        }
        $history["$number"] = @{ sha256 = $item.sha256; summary = $entry }
    }
    $model = $Live.current
    if ($model.metadata.revision -ne $state.current) {
        $model = Read-ViewerModel $Live.path $state.current $state
    }

    # Publish only after the new snapshot has passed the same checks as view.
    $public = [ordered]@{
        session_id = $state.id
        process_id = $PID
        current = $state.current
        status = switch ($state.last_attempt.status) {
            'running' { 'running' }
            'failed' { 'failed' }
            default { 'ready' }
        }
        revisions = @(foreach ($row in $history.psbase.Values) { $row.summary })
    }
    $Live.json = [Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $public -Depth 6 -Compress))
    $Live.state = $state
    $Live.history = $history
    $Live.current = $model
    $Live.hash = $hash
}

function Get-ViewerRevision($Live, [long] $Number) {
    if ($Number -eq $Live.current.metadata.revision) { return $Live.current }
    # Keep at most one previous GLB and contact sheet resident alongside current.
    if ($Number -ne $Live.previous.metadata.revision) {
        $Live.previous = Read-ViewerModel $Live.path $Number $Live.state
    }
    $Live.previous
}
