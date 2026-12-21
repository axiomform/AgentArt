# Only the atomically replaced Session.json makes a revision visible.
function New-SessionId {
    [guid]::NewGuid().ToString('N')
}

function Get-UtcTimestamp {
    [datetime]::UtcNow.ToString('o')
}

function Stop-Session($Code, $Reason) {
    $errorInfo = [InvalidOperationException]::new($Reason)
    $errorInfo.Data['code'] = $Code
    throw $errorInfo
}

function Get-LocalPath([string] $Path) {
    if ([string]::IsNullOrWhiteSpace($Path)) { Stop-Session invalid_argument 'Expected a path.' }
    $absolute = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Path)
    [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($absolute))
}

function Assert-PlainItem($Path) {
    if ([IO.File]::GetAttributes($Path) -band [IO.FileAttributes]::ReparsePoint) {
        Stop-Session unsafe_path "Refusing a link or junction at '$Path'."
    }
}

function New-PlainDirectory($Path) {
    $directory = [IO.Directory]::CreateDirectory($Path)
    Assert-PlainItem $directory.FullName
    $directory.FullName
}

function Get-ContentHash($Path) {
    Assert-PlainItem $Path
    $stream = [IO.File]::Open($Path, 'Open', 'Read', [IO.FileShare]'ReadWrite, Delete')
    try {
        (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash
    } finally {
        $stream.Dispose()
    }
}

function Copy-WorkingFile($Source, $Destination) {
    [IO.File]::Copy($Source, $Destination)
    [IO.FileInfo]::new($Destination).IsReadOnly = $false
}

function Read-JsonFile($Path) {
    Assert-PlainItem $Path
    # A reader must not block a concurrent rename of the index on Windows.
    $stream = [IO.File]::Open($Path, 'Open', 'Read', [IO.FileShare]'ReadWrite, Delete')
    try {
        $reader = [IO.StreamReader]::new($stream)
        $params = @{}
        if ($PSVersionTable.PSVersion -ge [version]'7.5') { $params.DateKind = 'String' }
        ConvertFrom-Json -InputObject $reader.ReadToEnd() -AsHashtable @params
    } catch {
        Stop-Session invalid_json "Cannot read '$Path': $($_.Exception.Message)"
    } finally {
        $stream.Dispose()
    }
}

function Write-JsonFile($Path, $Value) {
    $text = ConvertTo-Json -InputObject $Value -Depth 50
    $temp = "$Path.$(New-SessionId).tmp"
    try {
        [IO.File]::WriteAllText($temp, $text + [Environment]::NewLine)
        [IO.File]::Move($temp, $Path, $true)
    } finally {
        [IO.File]::Delete($temp)
    }
}

function Enter-SessionLock($Path) {
    $file = Join-Path $Path '.write.lock'
    if ([IO.File]::Exists($file)) { Assert-PlainItem $file }
    try {
        [IO.File]::Open($file, 'OpenOrCreate', 'ReadWrite', 'None')
    } catch [IO.IOException] {
        Stop-Session busy "Another writer holds the session lock at '$Path'."
    }
}

function Write-Session($Path, $State) {
    $State.updated_utc = Get-UtcTimestamp
    Write-JsonFile (Join-Path $Path 'Session.json') $State
}

function Read-Session($Path) {
    $file = Join-Path $Path 'Session.json'
    $state = Read-JsonFile $file
    if ($state.schema_version -ne 1) {
        Stop-Session unsupported_schema "Unsupported Session.json schema at '$Path'."
    }
    if ($state.id -isnot [string] -or $state.id -cnotmatch '^[a-f0-9]{32}$' -or $state.revisions -isnot [array] -or
        !$state.name -or !$state.entry -or !$state.defaults) {
        Stop-Session invalid_session "Invalid session metadata in '$file'."
    }
    $last = 0
    foreach ($item in $state.revisions) {
        if ($item.number -isnot [long] -or $item.number -le $last -or $item.sha256 -notmatch '^[a-f0-9]{64}$') {
            Stop-Session invalid_session "Invalid revision index in '$file'."
        }
        $last = $item.number
    }
    if (($last -and ($state.current -isnot [long] -or $state.current -notin $state.revisions.number)) -or
        (!$last -and $null -ne $state.current)) {
        Stop-Session invalid_session "Invalid current revision in '$file'."
    }
    $attempt = $state.last_attempt
    if ($attempt -and ($attempt.id -isnot [string] -or $attempt.id -cnotmatch '^[a-f0-9]{32}$' -or
        ($attempt.diagnostics -and $attempt.diagnostics -cnotin @(
            "attempts/$($attempt.id)/snapshot/Report.json", "attempts/$($attempt.id)/Failure.json"
        )))) {
        Stop-Session invalid_session "Invalid attempt in '$file'."
    }
    $state
}

function Get-RevisionNumber($Value) {
    [long]$number = 0
    if (![long]::TryParse($Value, [ref]$number) -or $number -le 0) {
        Stop-Session invalid_argument "Expected a positive revision number, got '$Value'."
    }
    $number
}

function Get-RevisionPath($Path, [long] $Number) {
    Join-Path $Path ('revisions/{0:D4}' -f $Number)
}

function Get-ArtifactPaths($Directory, $Report) {
    $views = [ordered]@{}
    foreach ($name in $Report.preview.views.psbase.Keys) {
        $views[$name] = Join-Path $Directory $Report.preview.views[$name].file
    }
    [ordered]@{
        source = Join-Path $Directory 'model.py'
        brief = Join-Path $Directory 'Brief.md'
        report = Join-Path $Directory 'Report.json'
        preview = Join-Path $Directory 'Preview.png'
        glb = Join-Path $Directory 'Model.glb'
        views = $views
    }
}

# Report paths must match the v2 contract before any of them is opened.
function Get-SnapshotFiles($Directory, $Report, $Settings) {
    $preview = $Report.preview
    if ($Report.schema_version -ne 2 -or $Report.errors -isnot [array] -or $Report.errors.Count -or
        $Report.artifacts.preview -cne 'Preview.png' -or $Report.artifacts.glb -cne 'Model.glb' -or
        $preview.sheet -cne 'Preview.png' -or $preview.views -isnot [Collections.IDictionary] -or
        $preview.views.psbase.Count -ne 4 -or
        $preview.layout -cnotin 'standard','overview' -or $preview.size -lt 128 -or $preview.size -gt 2048 -or
        $preview.layout -cne $Settings.layout -or $preview.size -ne $Settings.size -or
        $preview.clay -ne $Settings.clay -or $preview.variant -cne $Settings.variant -or
        $Report.export.variant -cne $Settings.variant -or $Report.export.format -cne 'glb' -or
        $Report.export.triangles -ne $Report.geometry.triangles -or !$Report.geometry.triangles) {
        throw 'Invalid or incomplete v2 Report.json for the requested preview and GLB.'
    }
    $names = @('model.py', 'Brief.md', 'Report.json', 'Preview.png', 'Model.glb')
    foreach ($name in $preview.views.psbase.Keys) {
        $view = $preview.views[$name]
        if ($name -cnotmatch '^[A-Za-z]+$' -or $name -ieq 'Preview' -or
            $view.file -isnot [string] -or $view.file -cne "$name.png" -or
            $view.target.Count -ne 3 -or $view.scale -le 0 -or $view.span -le 0) {
            throw "Invalid view '$name' or filename '$($view.file)' in Report.json."
        }
        $names += $view.file
    }
    $files = [ordered]@{}
    foreach ($name in $names) {
        $file = Join-Path $Directory $name
        $files[$name] = Get-ContentHash $file
        $length = [IO.FileInfo]::new($file).Length
        if (($name -ne 'Brief.md' -and !$length) -or ($name -eq 'Model.glb' -and $length -ne $Report.export.bytes)) {
            throw "Incomplete '$name' in '$Directory'."
        }
    }
    $files
}

function Read-Revision($Path, $State, $Number, [switch] $ManifestOnly) {
    $number = Get-RevisionNumber $Number
    $item = $State.revisions | Where-Object number -EQ $number
    if (!$item) { Stop-Session not_found "Revision $number is not committed." }
    $dir = Get-RevisionPath $Path $number
    try {
        Assert-PlainItem (Join-Path $Path 'revisions')
        Assert-PlainItem $dir
        $manifest = Join-Path $dir 'Revision.json'
        $revision = Read-JsonFile $manifest
        if ($revision.schema_version -ne 1 -or $revision.number -isnot [long] -or $revision.number -ne $number) {
            throw 'Unsupported schema or mismatched number in Revision.json.'
        }
        if ((Get-ContentHash $manifest) -cne $item.sha256) { throw 'Checksum mismatch for Revision.json.' }
        if ($ManifestOnly) { return $revision }
        $report = Read-JsonFile (Join-Path $dir 'Report.json')
        $files = Get-SnapshotFiles $dir $report $revision.settings
        # JSON keys named Count or Keys can mask PowerShell's dictionary properties.
        if ($revision.files -isnot [Collections.IDictionary] -or $revision.files.psbase.Count -ne $files.Count) {
            throw 'Invalid file list in Revision.json.'
        }
        foreach ($name in $files.Keys) {
            if ($revision.files[$name] -isnot [string] -or $revision.files[$name] -cne $files[$name]) {
                throw "Checksum mismatch for '$name'."
            }
        }
        $revision.files = $files
        @{ data = $revision; report = $report; paths = Get-ArtifactPaths $dir $report }
    } catch {
        Stop-Session corrupt_revision "Revision $number at '$dir': $($_.Exception.Message)"
    }
}

function Add-Revision($State, $Directory, $Revision) {
    $manifest = Join-Path $Directory 'Revision.json'
    Write-JsonFile $manifest $Revision
    foreach ($file in [IO.DirectoryInfo]::new($Directory).GetFiles()) { $file.IsReadOnly = $true }
    $State.revisions += @(@{ number = $Revision.number; sha256 = Get-ContentHash $manifest })
    $State.current = $Revision.number
    $State.defaults = $Revision.settings
}
