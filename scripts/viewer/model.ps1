# Pin a single verified revision or explicit export. No recipe is executed and
# no incoming HTTP request is ever interpreted as a filesystem path.
function Read-ViewerModel([string] $Path, [string] $Revision) {
    $directory = $Path
    $standalone = [IO.File]::Exists($Path)
    if ($standalone) {
        if ([IO.Path]::GetExtension($Path) -ine '.glb') { Stop-Session invalid_argument 'Expected a .glb file.' }
        $directory = [IO.Path]::GetDirectoryName($Path)
    } elseif (![IO.Directory]::Exists($Path)) {
        Stop-Session not_found "No session, export directory or GLB at '$Path'."
    }
    Assert-PlainItem $directory
    $report = $null
    $number = $null
    $name = [IO.Path]::GetFileName($directory)
    $file = Join-Path $directory 'Model.glb'
    $reportFile = Join-Path $directory 'Report.json'
    if (!$standalone -and [IO.File]::Exists((Join-Path $directory 'Session.json'))) {
        $state = Read-Session $directory
        $number = if ($Revision) { Get-RevisionNumber $Revision } else { $state.current }
        if (!$number) { Stop-Session not_found 'Build a successful session revision first.' }
        $snapshot = Read-Revision $directory $state $number
        $name = $state.name
        $file = $snapshot.paths.glb
        $report = $snapshot.report
    } elseif ($Revision) {
        Stop-Session invalid_argument '-Revision requires a session directory.'
    } elseif (!$standalone -or ($file -eq $Path -and [IO.File]::Exists($reportFile))) {
        if (![IO.File]::Exists($reportFile)) { Stop-Session not_found 'Missing Report.json. Supply a .glb file or a build directory.' }
        $report = Read-JsonFile $reportFile
        if ($report.schema_version -ne 2 -or $report.errors -isnot [array] -or $report.errors.Count -or
            $report.artifacts.glb -cne 'Model.glb' -or $report.export.format -cne 'glb') {
            Stop-Session invalid_report 'No successful GLB in Report.json. Use preview -Glb or export -Format glb.'
        }
        if ($report.name -and $report.name -ne 'model') { $name = $report.name }
    } else {
        $file = $Path
        $name = [IO.Path]::GetFileNameWithoutExtension($file)
    }

    if (![IO.File]::Exists($file)) { Stop-Session not_found "Missing GLB at '$file'." }
    Assert-PlainItem $file
    $bytes = [IO.File]::ReadAllBytes($file)
    if ($bytes.Length -le 20 -or [Text.Encoding]::ASCII.GetString($bytes, 0, 4) -cne 'glTF' -or
        [BitConverter]::ToUInt32($bytes, 4) -ne 2 -or [BitConverter]::ToUInt32($bytes, 8) -ne $bytes.Length -or
        [Text.Encoding]::ASCII.GetString($bytes, 16, 4) -cne 'JSON' -or
        [BitConverter]::ToUInt32($bytes, 12) -gt ($bytes.Length - 20) -or
        ($report -and $report.export.bytes -ne $bytes.Length)) {
        Stop-Session invalid_glb 'Invalid GLB 2.0 header or file length.'
    }
    $preview = $null
    if ($report.artifacts.preview -ceq 'Preview.png') {
        $png = Join-Path ([IO.Path]::GetDirectoryName($file)) 'Preview.png'
        if ([IO.File]::Exists($png)) {
            Assert-PlainItem $png
            $preview = [IO.File]::ReadAllBytes($png)
        }
    }
    @{
        glb = $bytes
        preview = $preview
        metadata = [ordered]@{
            name = [string]$name
            revision = $number
            dimensions = $report.dimensions
            triangles = $report.export.triangles
            bind_pose = [bool]$report.export.bind_pose_snapshot
            overview = $report.preview.layout -eq 'overview'
            preview = $null -ne $preview
        }
    }
}
