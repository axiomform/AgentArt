param($Result)

foreach ($notice in $Result.recovery) { $notice }
if (!$Result.ok) {
    "Error [$($Result.code)] $($Result.error)"
    if ($Result.stage) { "Stage: $($Result.stage)" }
    if ($Result.diagnostics) { "Diagnostics: $($Result.diagnostics)" }
    if ($Result.log) { "Log: $($Result.log)" }
    return
}

switch ($Result.command) {
    list {
        "Sessions in $($Result.root)"
        foreach ($item in $Result.sessions) {
            "$($item.name)   current $($item.current)   $($item.last_attempt.status)   $($item.updated_utc)"
            "  $($item.session_path)"
        }
        foreach ($issue in $Result.errors) { "Skipped $($issue.session_path) - $($issue.error)" }
    }
    new { "Created $($Result.name) at $($Result.session_path)" }
    status {
        "$($Result.name)   $($Result.session_path)"
        "Current $($Result.current)   Latest $($Result.latest)   Draft changed: $($Result.dirty)"
        "Dependencies: $($Result.dependencies.status)   Disk: $([math]::Round($Result.disk_bytes / 1MB, 2)) MiB"
        if ($Result.pending_restore) { "Interrupted restore of revision $($Result.pending_restore.revision)." }
        $last = $Result.last_attempt
        if ($last) {
            "Last build $($last.id)   $($last.status)   $($last.message)"
            if ($last.error) { "$($last.stage) - $($last.error)"; $last.diagnostics }
        }
        if ($Result.artifacts) { "Baseline revision $($Result.current)" }
    }
    history {
        foreach ($item in $Result.revisions) {
            if ($item.error) { $item.error; continue }
            "#$($item.number)   parent $($item.parent)   $($item.created_utc)   $($item.message)"
            "  $($item.vertices) vertices   $($item.triangles) triangles   $($item.bones) bones   $($item.glb_bytes) bytes"
            foreach ($warning in $item.warnings) { "  Warning: $warning" }
        }
        "Current $($Result.current)   Latest $($Result.latest)"
    }
    build {
        "Built revision $($Result.revision)   parent $($Result.parent)   Draft changed: $($Result.dirty)"
    }
    restore {
        "Restored revision $($Result.current)   Latest $($Result.latest)"
        if ($Result.backup) { "Backup: $($Result.backup)" }
    }
    compare {
        $comparison = $Result.comparison
        "A #$($comparison.a.revision) -> B #$($comparison.b.revision)   Same source: $($comparison.source_equal)"
        if (!$comparison.framing.comparable) {
            'Side by side only.'
            $comparison.framing.reasons
        }
        foreach ($name in 'width','height','depth') {
            $dim = $comparison.geometry.dimensions[$name]
            $percent = if ($null -ne $dim.percent) { ' ({0:+0.##;-0.##;0}%)' -f $dim.percent }
            '{0}  {1:F3} m -> {2:F3} m{3}' -f $name, $dim.a, $dim.b, $percent
        }
        $triangles = $comparison.geometry.triangles
        "Triangles  $($triangles.a) -> $($triangles.b)"
        $textures = $comparison.materials.textures
        foreach ($kind in 'added','removed','changed') {
            $names = $textures[$kind].psbase.Keys
            if ($names.Count) { "Textures $kind  $($names -join ', ')" }
        }
        if ($textures.unknown.Count) { "Texture content unavailable  $($textures.unknown -join ', ')" }
        $Result.preview
        $Result.report
    }
    save { "Saved revision $($Result.origin.revision) to $($Result.session_path)" }
}
if ($Result.artifacts) {
    $Result.artifacts.preview
    $Result.artifacts.glb
    $Result.artifacts.report
}
if ($Result.brief) { $Result.brief }
if ($Result.source) { $Result.source }
foreach ($warning in $Result.warnings) { "Warning: $warning" }
