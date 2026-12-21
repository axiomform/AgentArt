function Complete-Restore($State, $Revision) {
    $State.current = $Revision.number
    $State.defaults = $Revision.settings
    $State.last_restore = $State.pending_restore
    $State.Remove('pending_restore')
}

function Repair-Session($Path, $State) {
    # No other writer is active. Never infer a commit from a directory.
    $revisions = Join-Path $Path 'revisions'
    Assert-PlainItem $revisions
    $committed = @{}
    foreach ($item in $State.revisions) { $committed['{0:D4}' -f $item.number] = $true }
    foreach ($dir in [IO.Directory]::GetDirectories($revisions)) {
        $name = [IO.Path]::GetFileName($dir)
        if ($name -notmatch '^[0-9]+$' -or $committed[$name]) { continue }
        Assert-PlainItem $dir
        $attempts = New-PlainDirectory (Join-Path $Path 'attempts')
        $destination = Join-Path $attempts "unpublished-$name-$(New-SessionId)"
        [IO.Directory]::Move($dir, $destination)
        "Isolated unpublished revision $name at '$destination'."
    }
    $attempt = $State.last_attempt
    if ($attempt.status -eq 'running') {
        $attempts = New-PlainDirectory (Join-Path $Path 'attempts')
        $work = New-PlainDirectory (Join-Path $attempts $attempt.id)
        $attempt.status = 'failed'
        $attempt.stage = 'interrupted'
        $attempt.error = 'Build interrupted before publication.'
        $attempt.diagnostics = "attempts/$($attempt.id)/Failure.json"
        Write-JsonFile (Join-Path $work 'Failure.json') $attempt
        Write-Session $Path $State
        "Recovered interrupted build $($attempt.id). Inputs and logs in '$work'."
    }
    $pending = $State.pending_restore
    if ($pending) {
        $draft = Get-ContentHash (Join-Path $Path 'model.py')
        if ($draft -ceq $pending.target_sha256) {
            $target = Read-Revision $Path $State $pending.revision
            if ($target.data.files['model.py'] -cne $draft) { throw 'Invalid restore record.' }
            Complete-Restore $State $target.data
            "Completed interrupted restore of revision $($pending.revision)."
        } else {
            $State.Remove('pending_restore')
            "Cancelled interrupted restore of revision $($pending.revision). Kept the draft and previous baseline."
        }
        Write-Session $Path $State
    }
}

function Restore-Revision($Path, $State, $Number, $Backup) {
    $target = Read-Revision $Path $State $Number
    $draft = Join-Path $Path 'model.py'
    $before = Get-ContentHash $draft
    $backupPath = $null
    if ($Backup) {
        $backups = New-PlainDirectory (Join-Path $Path 'backups')
        $dir = New-PlainDirectory (Join-Path $backups (New-SessionId))
        $backupPath = Join-Path $dir 'model.py'
        [IO.File]::Copy($draft, $backupPath)
        if ((Get-ContentHash $backupPath) -cne $before) { throw "Backup verification failed at '$backupPath'." }
    } else {
        # A missing image in the previous baseline must not prevent switching to a healthy version.
        $base = Read-Revision $Path $State $State.current -ManifestOnly
        if ($before -cne $base.files['model.py']) {
            Stop-Session dirty_draft "Unbuilt changes in '$draft'. Use restore -Backup to preserve them first."
        }
    }
    $temp = Join-Path $Path ".restore-$(New-SessionId).tmp"
    try {
        Copy-WorkingFile $target.paths.source $temp
        if ((Get-ContentHash $temp) -cne $target.data.files['model.py']) { throw 'Restore source changed.' }
        $State.pending_restore = [ordered]@{
            started_utc = Get-UtcTimestamp
            previous = $State.current
            revision = $target.data.number
            previous_sha256 = $before
            target_sha256 = $target.data.files['model.py']
            backup = if ($backupPath) { [IO.Path]::GetRelativePath($Path, $backupPath) }
        }
        Write-Session $Path $State
        if ((Get-ContentHash $draft) -cne $before) { Stop-Session dirty_draft "Draft changed during restore: '$draft'." }
        [IO.File]::Move($temp, $draft, $true)
        Complete-Restore $State $target.data
        Write-Session $Path $State
    } finally {
        [IO.File]::Delete($temp)
    }
    @{
        current = $State.current
        latest = $State.revisions[-1].number
        source = $draft
        backup = $backupPath
        settings = $State.defaults
    }
}

function Save-Revision($Path, $State, $Number, $OutputDirectory) {
    $snapshot = Read-Revision $Path $State $Number
    $out = Get-LocalPath $OutputDirectory
    # Check existing ancestors too, including junctions and alternate Windows path spellings.
    for ($dir = [IO.DirectoryInfo]::new($out); $dir; $dir = $dir.Parent) {
        if ($dir.Exists) { Assert-PlainItem $dir.FullName }
        if ($dir.FullName -eq $Path) {
            Stop-Session unsafe_path "Save outside the workspace at '$Path'."
        }
        $manifest = Join-Path $dir.FullName 'Session.json'
        if ($dir.FullName -eq $out -or ![IO.File]::Exists($manifest)) { continue }
        # A CLI receipt saved as session.json has the same ID but no workspace index.
        $candidate = Read-JsonFile $manifest
        if ($candidate.id -ceq $State.id -and $candidate.schema_version -and $candidate.revisions -is [array]) {
            Stop-Session unsafe_path "Save outside the workspace identified by '$manifest'."
        }
    }
    $revision = $snapshot.data
    $saved = New-SessionState $State.name $revision.entry $null
    $saved.origin = [ordered]@{ session_id = $State.id; revision = $revision.number }
    $saved.project = $null -ne $revision.environment.project
    Publish-Workspace $out $saved {
        param($Directory)
        $first = New-PlainDirectory (Get-RevisionPath $Directory 1)
        $source = [IO.Path]::GetDirectoryName($snapshot.paths.source)
        foreach ($name in $revision.files.Keys) {
            [IO.File]::Copy((Join-Path $source $name), (Join-Path $first $name))
        }
        foreach ($name in 'model.py','Brief.md') {
            $file = Join-Path $Directory $name
            Copy-WorkingFile (Join-Path $first $name) $file
            if ((Get-ContentHash $file) -cne $revision.files[$name]) { throw "Failed to copy '$name'." }
        }
        $revision.origin = $saved.origin
        $revision.number = 1
        $revision.parent = $null
        $revision.frame_from = $null
        Add-Revision $saved $first $revision
        [void](Read-Revision $Directory $saved 1)
    }
    $summary = Get-SessionSummary $out $saved
    $summary.origin = $saved.origin
    $summary.artifacts = Get-ArtifactPaths (Get-RevisionPath $out 1) $snapshot.report
    $summary.warnings = @($snapshot.report.warnings)
    if ($saved.project) { $summary.warnings += 'Rebind the project with build -ImportRoot <directory>.' }
    $summary
}
