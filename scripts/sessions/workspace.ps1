function Get-SessionRoot($Root) {
    if ($Root) { return Get-LocalPath $Root }
    Join-Path ([IO.Path]::GetTempPath()) 'AgentArt/Sessions'
}

function Get-RepositoryInfo($Directory) {
    $info = [ordered]@{ commit = $null; dirty = $null; relative_path = $null }
    if (![IO.Directory]::Exists($Directory) -or !(Get-Command git -CommandType Application -ErrorAction Ignore)) {
        return $info
    }
    $PSNativeCommandUseErrorActionPreference = $false
    $position = & git -C $Directory rev-parse HEAD --show-prefix 2>$null
    if (!$LASTEXITCODE) {
        $info.commit = $position[0]
        $info.relative_path = if ($position[1]) { $position[1].TrimEnd('/') } else { '.' }
        $changes = & git --no-optional-locks -C $Directory status --porcelain 2>$null
        if (!$LASTEXITCODE) { $info.dirty = [bool]$changes }
    }
    $info
}

function Get-Dependencies($Required, $ImportRoot, $Previous) {
    $info = [ordered]@{ status = 'standalone'; import_root = $ImportRoot; warnings = @() }
    if (!$Required) { return $info }
    $info.recorded = $Previous
    if (!$ImportRoot -or ![IO.Directory]::Exists($ImportRoot)) {
        $info.status = if ($ImportRoot) { 'missing' } else { 'unbound' }
        $info.warnings += "Project import root is $($info.status). Use build -ImportRoot <directory> to bind it."
        return $info
    }
    $info.actual = Get-RepositoryInfo $ImportRoot
    $info.status = 'available'
    if (!$info.actual.commit -or $null -eq $info.actual.dirty) {
        $info.status = 'unknown'
        $info.warnings += 'Project version or worktree state is unknown.'
    }
    if ($Previous) {
        foreach ($field in 'commit', 'relative_path', 'dirty') {
            if ($null -ne $Previous[$field] -and $null -ne $info.actual[$field] -and
                $info.actual[$field] -cne $Previous[$field]) {
                $info.status = 'drift'
                $info.warnings += "Project $field changed from '$($Previous[$field])' to '$($info.actual[$field])'."
            }
        }
    }
    if ($info.actual.dirty) { $info.warnings += 'Project has uncommitted changes. External files are not archived.' }
    $info
}

function Get-SessionSummary($Path, $State) {
    $attempt = $State.last_attempt
    if ($attempt) {
        $attempt = $attempt + @{ }
        if ($attempt.diagnostics) { $attempt.diagnostics = Join-Path $Path $attempt.diagnostics }
        $attempt.directory = Join-Path $Path "attempts/$($attempt.id)"
    }
    [ordered]@{
        session_path = $Path
        id = $State.id
        name = $State.name
        updated_utc = $State.updated_utc
        current = $State.current
        latest = $State.revisions[-1].number
        last_attempt = $attempt
        brief = Join-Path $Path 'Brief.md'
        source = Join-Path $Path 'model.py'
    }
}

function Get-SessionList($Root) {
    $root = Get-SessionRoot $Root
    $sessions = @()
    $errors = @()
    if ([IO.Directory]::Exists($root)) {
        foreach ($dir in [IO.Directory]::EnumerateDirectories($root)) {
            if ([IO.Path]::GetFileName($dir) -like '.agentart-*' -or
                ![IO.File]::Exists((Join-Path $dir 'Session.json'))) { continue }
            try {
                Assert-PlainItem $dir
                $state = Read-Session $dir
                $sessions += Get-SessionSummary $dir $state
            } catch {
                $errors += @{ session_path = $dir; error = $_.Exception.Message }
            }
        }
    }
    @{ root = $root; sessions = @($sessions | Sort-Object { $_.updated_utc } -Descending); errors = $errors }
}

function Get-SessionStatus($Path, $State) {
    $summary = Get-SessionSummary $Path $State
    $current = if ($State.current) { Read-Revision $Path $State $State.current }
    $summary.Remove('session_path')
    $summary.dirty = !$current -or ![IO.File]::Exists($summary.source) -or
        (Get-ContentHash $summary.source) -cne $current.data.files['model.py']
    $summary.current_preview = $current.paths.preview
    $summary.artifacts = $current.paths
    $summary.defaults = $State.defaults
    $summary.entry = $State.entry
    $summary.origin = $State.origin
    $summary.pending_restore = $State.pending_restore
    $summary.last_restore = $State.last_restore
    $summary.dependencies = Get-Dependencies $State.project $State.import_root $current.data.environment.project
    $summary.warnings = @($summary.dependencies.warnings)
    if ($current) { $summary.warnings += $current.report.warnings }
    $enum = [IO.EnumerationOptions]::new()
    $enum.RecurseSubdirectories = $true
    $enum.AttributesToSkip = [IO.FileAttributes]::ReparsePoint
    $summary.disk_bytes = 0L
    foreach ($file in [IO.DirectoryInfo]::new($Path).EnumerateFiles('*', $enum)) {
        $summary.disk_bytes += [math]::Max(0L, $file.Length)
    }
    $summary
}

function Get-SessionHistory($Path, $State) {
    $rows = foreach ($item in $State.revisions) {
        try {
            $snapshot = Read-Revision $Path $State $item.number
            $report = $snapshot.report
            [ordered]@{
                number = $item.number
                parent = $snapshot.data.parent
                created_utc = $snapshot.data.created_utc
                message = $snapshot.data.message
                dimensions = $report.dimensions
                vertices = $report.geometry.vertices
                triangles = $report.geometry.triangles
                bones = $report.rigging.bones
                glb_bytes = $report.export.bytes
                warnings = $report.warnings
                artifacts = $snapshot.paths
            }
        } catch {
            @{ number = $item.number; error = $_.Exception.Message }
        }
    }
    @{ current = $State.current; latest = $State.revisions[-1].number; revisions = @($rows) }
}

function New-SessionState($Name, $Entry, $ImportRoot) {
    [ordered]@{
        schema_version = 1
        id = New-SessionId
        name = $Name
        created_utc = Get-UtcTimestamp
        entry = $Entry
        project = [bool]$ImportRoot
        import_root = $ImportRoot
        defaults = [ordered]@{ layout = 'standard'; size = 512; variant = $null; clay = $false }
        current = $null
        revisions = @()
        last_attempt = $null
    }
}

# Publish both new and saved workspaces with one non-overwriting sibling rename.
function Publish-Workspace($Destination, $State, [scriptblock] $Populate) {
    if ([IO.Directory]::Exists($Destination) -or [IO.File]::Exists($Destination)) {
        Stop-Session already_exists "Destination already exists: '$Destination'."
    }
    $parent = [IO.Path]::GetDirectoryName($Destination)
    $temp = Join-Path $parent ".agentart-$(New-SessionId)"
    try {
        [void](New-PlainDirectory (Join-Path $temp 'revisions'))
        & $Populate $temp
        Write-Session $temp $State
        [IO.Directory]::Move($temp, $Destination)
    } finally {
        if ([IO.Directory]::Exists($temp) -and [IO.Path]::GetDirectoryName($temp) -eq $parent) {
            Remove-Item -LiteralPath $temp -Recurse -Force
        }
    }
}

function New-CreativeSession($Name, $Options) {
    if ([string]::IsNullOrWhiteSpace($Name)) { Stop-Session invalid_argument 'Provide a name for the session.' }
    $entry = if ($Options.Entry) { $Options.Entry } else { 'build' }
    if ($entry -notmatch '^[\p{L}_][\p{L}\p{Nd}_]*$') { Stop-Session invalid_argument "Invalid entry '$entry'." }
    $root = Get-SessionRoot $Options.Root
    $importRoot = if ($Options.ImportRoot) { Get-LocalPath $Options.ImportRoot }
    if ($importRoot -and ![IO.Directory]::Exists($importRoot)) {
        Stop-Session missing_dependency "Missing -ImportRoot directory '$importRoot'."
    }
    $state = New-SessionState $Name $entry $importRoot
    $slug = ($Name -replace '[^\p{L}\p{Nd}_-]+', '-').Trim('-')
    if (!$slug) { $slug = 'Session' }
    $slug = $slug.Substring(0, [math]::Min($slug.Length, 60))
    $path = Join-Path $root "$slug-$($state.id)"
    Publish-Workspace $path $state {
        param($Directory)
        $source = Join-Path $Directory 'model.py'
        if ($Options.Recipe) {
            Copy-WorkingFile (Get-LocalPath $Options.Recipe) $source
        } else {
            $template = [IO.File]::ReadAllText("$PSScriptRoot/model.py")
            [IO.File]::WriteAllText($source, $template.Replace('def build()', "def $entry()"))
        }
        $brief = "# $Name`n`n$($Options.Brief)`n`n## Constraints`n`n## Decisions`n`n## Next steps`n"
        [IO.File]::WriteAllText((Join-Path $Directory 'Brief.md'), $brief)
    }
    $summary = Get-SessionSummary $path $state
    $summary.dirty = $true
    $summary.warnings = @()
    if (!$Options.Root) {
        $summary.warnings += 'Temporary workspace. The system may clear it. Save a revision or use -Root for lasting history.'
    }
    $summary
}
