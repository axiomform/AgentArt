. "$PSScriptRoot/../runtime.ps1"

function Get-BuildSettings($Defaults, $Options) {
    $settings = $Defaults + @{}
    if ($Options.Layout) {
        if ($Options.Layout -notin 'standard', 'overview') { Stop-Session invalid_argument 'Unknown layout.' }
        $settings.layout = $Options.Layout.ToLowerInvariant()
    }
    if ($Options.ContainsKey('Size')) {
        [int]$size = 0
        if (![int]::TryParse($Options.Size, [ref]$size) -or $size -lt 128 -or $size -gt 2048) {
            Stop-Session invalid_argument 'Expected -Size between 128 and 2048.'
        }
        $settings.size = $size
    }
    if (([int][bool]$Options.Variant + [int][bool]$Options.Clay + [int][bool]$Options.DefaultMaterial) -gt 1) {
        Stop-Session invalid_argument 'Use only one of -Variant, -Clay or -DefaultMaterial.'
    }
    if ($Options.Variant -or $Options.Clay -or $Options.DefaultMaterial) {
        $settings.variant = $Options.Variant
        $settings.clay = [bool]$Options.Clay
    }
    $settings
}

function Invoke-SessionBuild($Path, $State, $Options, $Result) {
    $settings = Get-BuildSettings $State.defaults $Options
    if ($Options.FrameFrom -and $Options.Reframe) {
        Stop-Session invalid_argument 'Use either -FrameFrom or -Reframe.'
    }
    if ($State.current -and $settings.layout -ne $State.defaults.layout -and !$Options.Reframe) {
        Stop-Session invalid_argument 'Changing the layout requires -Reframe.'
    }
    $frame = if ($Options.FrameFrom) { Get-RevisionNumber $Options.FrameFrom } elseif (!$Options.Reframe) { $State.current }
    $attempt = [ordered]@{
        id = New-SessionId
        started_utc = Get-UtcTimestamp
        status = 'running'
        parent = $State.current
        message = [string]$Options.Message
        settings = $settings
        frame_from = $frame
    }
    $attempts = New-PlainDirectory (Join-Path $Path 'attempts')
    $work = New-PlainDirectory (Join-Path $attempts $attempt.id)
    $stage = New-PlainDirectory (Join-Path $work 'snapshot')
    $progress = Join-Path $work 'Progress.json'
    $log = Join-Path $work 'Blender.log'
    $source = Join-Path $Path 'model.py'
    $State.last_attempt = $attempt
    Write-Session $Path $State
    $Result.attempt_id = $attempt.id
    $phase = 'freeze'
    try {
        foreach ($name in 'model.py', 'Brief.md') {
            $file = Join-Path $Path $name
            Assert-PlainItem $file
            [IO.File]::Copy($file, (Join-Path $stage $name))
        }
        $recipe = Join-Path $stage 'model.py'
        $attempt.source_sha256 = Get-ContentHash $recipe
        $attempt.brief_sha256 = Get-ContentHash (Join-Path $stage 'Brief.md')
        $attempt.entry = $State.entry
        Write-JsonFile (Join-Path $work 'Inputs.json') $attempt
        Write-Session $Path $State

        $phase = 'dependencies'
        $base = if ($State.current) { Read-Revision $Path $State $State.current }
        $importRoot = if ($Options.ImportRoot) { Get-LocalPath $Options.ImportRoot } else { $State.import_root }
        $dependencies = Get-Dependencies ($State.project -or $importRoot) $importRoot $base.data.environment.project
        if ($dependencies.status -in 'missing','unbound') {
            Stop-Session missing_dependency $dependencies.warnings[0]
        }
        $environment = [ordered]@{
            blender = "$AgentArtBlenderVersion LTS"
            agentart = Get-RepositoryInfo (Get-LocalPath "$PSScriptRoot/../..")
            project = $dependencies.actual
        }
        $arguments = @('preview', $recipe, '--entry', $State.entry, '--output', $stage, '--glb',
            '--layout', $settings.layout, '--size', $settings.size, '--progress', $progress)
        if ($importRoot) { $arguments += '--import-root', $importRoot }
        if ($settings.variant) { $arguments += '--variant', $settings.variant }
        if ($settings.clay) { $arguments += '--clay' }
        if ($frame) {
            $reference = if ($frame -eq $State.current) { $base } else { Read-Revision $Path $State $frame }
            if ($reference.report.preview.layout -ne $settings.layout) {
                Stop-Session invalid_argument "Revision $frame uses a different layout. Use -Reframe."
            }
            $arguments += '--frame-from', $reference.paths.report
        }

        $phase = 'blender'
        & "$PSScriptRoot/../blender.ps1" -BlenderPath $Options.BlenderPath -Script "$PSScriptRoot/../cli.py" -ScriptArgs $arguments *> $log
        $phase = 'validate'
        $report = Read-JsonFile (Join-Path $stage 'Report.json')
        $files = Get-SnapshotFiles $stage $report $settings
        if ($files['model.py'] -cne $attempt.source_sha256 -or $files['Brief.md'] -cne $attempt.brief_sha256) {
            throw 'Frozen inputs changed during the build.'
        }
        if ([IO.Directory]::GetFileSystemEntries($stage).Count -ne $files.Count) {
            throw 'Unexpected files in the revision directory.'
        }

        $phase = 'publish'
        $number = [long]$State.revisions[-1].number + 1
        $revision = [ordered]@{
            schema_version = 1
            number = $number
            parent = $State.current
            created_utc = Get-UtcTimestamp
            message = $attempt.message
            entry = $State.entry
            settings = $settings
            frame_from = $frame
            environment = $environment
            files = $files
        }
        # Do not expose the new index to the failure handler until publication succeeds.
        $next = $State + @{}
        $next.project = [bool]$importRoot
        $next.import_root = $importRoot
        $next.last_attempt = $attempt + @{ revision = $number; finished_utc = Get-UtcTimestamp }
        $next.last_attempt.status = 'success'
        Add-Revision $next $stage $revision
        $destination = Get-RevisionPath $Path $number
        [IO.Directory]::Move($stage, $destination)
        Write-Session $Path $next
    } catch {
        $reason = $_.Exception.Message
        $code = $_.Exception.Data['code']
        if ($phase -eq 'blender' -and [IO.File]::Exists($progress)) {
            try {
                $detail = Read-JsonFile $progress
                $phase = $detail.stage
                if ($detail.error) { $reason = $detail.error }
            } catch { $reason += " Unreadable progress record: $($_.Exception.Message)" }
        }
        $attempt.status = 'failed'
        $attempt.finished_utc = Get-UtcTimestamp
        $attempt.stage = $phase
        $attempt.error = $reason
        $diagnostic = if ($phase -eq 'inspect' -and [IO.File]::Exists((Join-Path $stage 'Report.json'))) {
            'snapshot/Report.json'
        } else { 'Failure.json' }
        $attempt.diagnostics = "attempts/$($attempt.id)/$diagnostic"
        $Result.stage = $phase
        $Result.diagnostics = Join-Path $work $diagnostic
        if ([IO.File]::Exists($log)) { $Result.log = $log }
        Write-JsonFile (Join-Path $work 'Failure.json') $attempt
        Write-Session $Path $State
        if (!$code) { $code = 'build_failed' }
        Stop-Session $code $reason
    }

    $Result.revision = $number
    $Result.parent = $revision.parent
    $Result.frame_from = $frame
    $Result.settings = $settings
    $Result.log = $log
    $Result.artifacts = Get-ArtifactPaths $destination $report
    $Result.warnings = @($report.warnings) + @($dependencies.warnings)
    try {
        $Result.dirty = (Get-ContentHash $source) -cne $attempt.source_sha256
    } catch {
        $Result.dirty = $true
        $Result.warnings += "Could not check draft after publication: $($_.Exception.Message)"
    }
}
