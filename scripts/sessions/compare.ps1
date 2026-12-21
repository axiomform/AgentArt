function Get-Delta($A, $B) {
    $delta = $B - $A
    [ordered]@{ a = $A; b = $B; delta = $delta; percent = if ($A) { 100.0 * $delta / $A } }
}

function Get-MapChanges($A, $B) {
    $changes = [ordered]@{ added = [ordered]@{}; removed = [ordered]@{}; changed = [ordered]@{} }
    foreach ($name in $A.psbase.Keys) {
        if (!$B.Contains($name)) {
            $changes.removed[$name] = $A[$name]
        } elseif ((ConvertTo-Json -InputObject $A[$name] -Compress -Depth 10) -cne
                  (ConvertTo-Json -InputObject $B[$name] -Compress -Depth 10)) {
            $changes.changed[$name] = @{ a = $A[$name]; b = $B[$name] }
        }
    }
    foreach ($name in $B.psbase.Keys) {
        if (!$A.Contains($name)) { $changes.added[$name] = $B[$name] }
    }
    $changes
}

function Get-EmbeddedTextureHashes($Path) {
    # Older reports only recorded dimensions. Resolve the actual material bindings
    # in the verified GLB without starting Blender or touching the snapshot.
    $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($Path))
    $sha = [Security.Cryptography.SHA256]::Create()
    try {
        $stream = $reader.BaseStream
        if ($reader.ReadUInt32() -ne 0x46546C67 -or $reader.ReadUInt32() -ne 2 -or
            $reader.ReadUInt32() -ne $stream.Length) { throw 'Invalid GLB header.' }
        $size = $reader.ReadUInt32()
        if ($reader.ReadUInt32() -ne 0x4E4F534A -or $size -gt $stream.Length - 28) {
            throw 'Invalid GLB JSON chunk.'
        }
        $doc = [Text.Encoding]::UTF8.GetString($reader.ReadBytes($size)) | ConvertFrom-Json -AsHashtable
        $length = $reader.ReadUInt32()
        if ($reader.ReadUInt32() -ne 0x004E4942 -or $length -ne $stream.Length - $stream.Position) {
            throw 'Invalid GLB binary chunk.'
        }
        $start = $stream.Position
        $material = $doc.materials[0]
        $pbr = $material.pbrMetallicRoughness
        $bindings = @{
            BaseColor = $pbr.baseColorTexture
            MetallicSmoothness = $pbr.metallicRoughnessTexture
            Emission = $material.emissiveTexture
        }
        $hashes = [Collections.Hashtable]::new([StringComparer]::Ordinal)
        foreach ($name in $bindings.Keys) {
            $binding = $bindings[$name]
            if (!$binding) { continue }
            $image = $doc.images[$doc.textures[$binding.index].source]
            $view = $doc.bufferViews[$image.bufferView]
            $offset = [long]$view.byteOffset
            if ($image.mimeType -cne 'image/png' -or $view.buffer -ne 0 -or $offset -lt 0 -or
                $view.byteLength -le 0 -or $view.byteLength -gt $length - $offset) {
                throw "Invalid embedded image for $name."
            }
            $stream.Position = $start + $offset
            $digest = $sha.ComputeHash($reader.ReadBytes($view.byteLength))
            $hashes[$name] = [BitConverter]::ToString($digest).Replace('-', '').ToLowerInvariant()
        }
        $hashes
    } catch {
        Stop-Session corrupt_revision "Cannot read embedded textures from '$Path': $($_.Exception.Message)"
    } finally {
        $reader.Dispose()
        $sha.Dispose()
    }
}

function Get-ComparisonTextures($Snapshot, $UseEmbedded) {
    $report = $Snapshot.report
    $maps = $report.materials.textures
    if ($UseEmbedded) { $hashes = Get-EmbeddedTextureHashes $Snapshot.paths.glb }
    $result = [Collections.Specialized.OrderedDictionary]::new([StringComparer]::Ordinal)
    foreach ($name in $maps.psbase.Keys) {
        $key = if ($name -ceq 'BaseColor' -and $report.export.variant) { $report.export.variant } else { $name }
        $texture = $maps[$key]
        $result[$name] = [ordered]@{
            width = $texture.width
            height = $texture.height
            sha256 = if ($UseEmbedded) { $hashes[$name] } else { $texture.sha256 }
        }
    }
    $result
}

function Get-TextureChanges($Left, $Right) {
    # Never compare the hash of an encoded PNG with that of the source RGBA8 bytes.
    $embedded = $false
    foreach ($report in $Left.report,$Right.report) {
        foreach ($map in $report.materials.textures.psbase.Values) {
            if (!$map.sha256) { $embedded = $true }
        }
    }
    $a = Get-ComparisonTextures $Left $embedded
    $b = Get-ComparisonTextures $Right $embedded
    $changes = Get-MapChanges $a $b
    $changes.hash_source = if ($embedded) { 'glb_png' } else { 'rgba8' }
    # Unused color variants are not embedded in a GLB.
    $changes.unknown = @($a.psbase.Keys | Where-Object { $b.Contains($_) -and (!$a[$_].sha256 -or !$b[$_].sha256) })
    $changes
}

function Get-FramingDifferences($A, $B) {
    $left = $A.preview
    $right = $B.preview
    if ($left.layout -cne $right.layout) { "Layouts differ: $($left.layout) / $($right.layout)." }
    if ($left.size -ne $right.size) { "View sizes differ: $($left.size) / $($right.size) px." }
    if (($left.views.psbase.Keys -join ',') -cne ($right.views.psbase.Keys -join ',')) { 'View names or order differ.' }
    foreach ($name in $left.views.psbase.Keys) {
        if (!$right.views.Contains($name)) { continue }
        foreach ($field in 'target', 'scale', 'span') {
            $x = @($left.views[$name][$field])
            $y = @($right.views[$name][$field])
            for ($i = 0; $i -lt $x.Count; $i++) {
                $scale = [math]::Max(1.0, [math]::Max([math]::Abs($x[$i]), [math]::Abs($y[$i])))
                if ([math]::Abs($x[$i] - $y[$i]) -gt 1e-6 * $scale) {
                    "$name $field differs."
                    break
                }
            }
        }
    }
    foreach ($side in 'A','B') {
        $report = if ($side -eq 'A') { $A } else { $B }
        foreach ($warning in $report.warnings) {
            if ($warning -like '*beyond the locked * frame*') { "$side - $warning. Use -Reframe." }
        }
    }
}

function Get-ComparisonSide($Path, $Snapshot) {
    [ordered]@{
        revision = $Snapshot.data.number
        source = [IO.Path]::GetRelativePath($Path, $Snapshot.paths.source)
        report = [IO.Path]::GetRelativePath($Path, $Snapshot.paths.report)
        layout = $Snapshot.report.preview.layout
        size = $Snapshot.report.preview.size
    }
}

function Get-Comparison($Path, $Left, $Right) {
    $a = $Left.report
    $b = $Right.report
    $reasons = @(Get-FramingDifferences $a $b)
    $dimensions = [ordered]@{}
    foreach ($axis in 'width','height','depth') {
        $dimensions[$axis] = Get-Delta $a.dimensions[$axis] $b.dimensions[$axis]
    }
    $bounds = [ordered]@{}
    foreach ($key in 'min','max','center') {
        $bounds[$key] = @(foreach ($i in 0..2) { Get-Delta $a.bounds[$key][$i] $b.bounds[$key][$i] })
    }
    [ordered]@{
        schema_version = 1
        direction = 'B - A'
        a = Get-ComparisonSide $Path $Left
        b = Get-ComparisonSide $Path $Right
        source_equal = $Left.data.files['model.py'] -ceq $Right.data.files['model.py']
        framing = @{ comparable = !$reasons.Count; reasons = $reasons }
        geometry = [ordered]@{
            units = 'm'
            dimensions = $dimensions
            bounds = $bounds
            vertices = Get-Delta $a.geometry.vertices $b.geometry.vertices
            triangles = Get-Delta $a.geometry.triangles $b.geometry.triangles
        }
        export = [ordered]@{
            vertices = Get-Delta $a.export.vertices $b.export.vertices
            bytes = Get-Delta $a.export.bytes $b.export.bytes
            bind_pose_snapshot = @{ a = $a.export.bind_pose_snapshot; b = $b.export.bind_pose_snapshot }
        }
        materials = [ordered]@{
            variant = @{ a = $a.preview.variant; b = $b.preview.variant }
            clay = @{ a = $a.preview.clay; b = $b.preview.clay }
            emission = @{ a = $a.materials.emission; b = $b.materials.emission }
            textures = Get-TextureChanges $Left $Right
            variants = @{ a = $a.materials.variants; b = $b.materials.variants }
        }
        rigging = [ordered]@{
            bones = Get-Delta $a.rigging.bones $b.rigging.bones
            mounts = Get-MapChanges $a.rigging.mounts $b.rigging.mounts
            sockets = Get-MapChanges $a.rigging.sockets $b.rigging.sockets
        }
        warnings = @{
            added = @($b.warnings | Where-Object { $_ -cnotin $a.warnings })
            removed = @($a.warnings | Where-Object { $_ -cnotin $b.warnings })
        }
    }
}

# The Windows launcher already has System.Drawing. Use the saved display pixels at native resolution.
function Write-ComparisonSheet($File, $Comparison, $Left, $Right) {
    $width = 2 * ($Comparison.a.size + $Comparison.b.size) + 4
    $height = 2 * [math]::Max($Comparison.a.size, $Comparison.b.size)
    $unit = [int][math]::Clamp([math]::Min($Comparison.a.size, $Comparison.b.size) / 25, 9, 28)
    $header = 6 * $unit
    $footer = if ($Comparison.framing.comparable) { 0 } else { 4 * $unit }
    $bitmap = [Drawing.Bitmap]::new([int]$width, [int]($height + $header + $footer))
    $canvas = [Drawing.Graphics]::FromImage($bitmap)
    $title = [Drawing.Font]::new('Segoe UI', 2.3 * $unit, [Drawing.FontStyle]::Bold, [Drawing.GraphicsUnit]::Pixel)
    $small = [Drawing.Font]::new('Segoe UI', 1.4 * $unit, [Drawing.GraphicsUnit]::Pixel)
    try {
        $canvas.Clear([Drawing.Color]::FromArgb(19, 25, 35))
        $canvas.TextRenderingHint = [Drawing.Text.TextRenderingHint]::AntiAliasGridFit
        $x = 0
        foreach ($side in 'A','B') {
            $item = $Comparison[$side.ToLowerInvariant()]
            $path = if ($side -eq 'A') { $Left } else { $Right }
            $ink = if ($side -eq 'A') { [Drawing.Brushes]::LightSkyBlue } else { [Drawing.Brushes]::Wheat }
            $canvas.DrawString("$side   /   Revision $($item.revision)", $title, $ink, $x + $unit, 0.5 * $unit)
            $subtitle = "$($item.layout.ToUpperInvariant())    /    $($item.size) PX PER VIEW"
            $canvas.DrawString($subtitle, $small, [Drawing.Brushes]::LightGray, $x + $unit, 3.6 * $unit)
            $image = [Drawing.Image]::FromFile($path)
            try {
                if ($image.Width -ne 2 * $item.size -or $image.Height -ne $image.Width) {
                    throw "Unexpected sheet dimensions at '$path'."
                }
                $y = $header + ($height - $image.Height) / 2
                # Supply both pixel rectangles so display DPI cannot scale or crop a sheet.
                $rect = [Drawing.Rectangle]::new($x, $y, $image.Width, $image.Height)
                $canvas.DrawImage($image, $rect, 0, 0, $image.Width, $image.Height, [Drawing.GraphicsUnit]::Pixel)
                $x += $image.Width + 4
            } finally { $image.Dispose() }
        }
        if ($footer) {
            $canvas.DrawString('Side by side only. Check framing in Comparison.json.', $small,
                [Drawing.Brushes]::Wheat, $unit, $height + $header + $unit)
        }
        $bitmap.Save($File, [Drawing.Imaging.ImageFormat]::Png)
    } finally {
        $small.Dispose()
        $title.Dispose()
        $canvas.Dispose()
        $bitmap.Dispose()
    }
}

function Compare-Revisions($Path, $State, $First, $Second) {
    $left = Read-Revision $Path $State $First
    $right = Read-Revision $Path $State $Second
    $comparison = Get-Comparison $Path $left $right
    $comparisons = New-PlainDirectory (Join-Path $Path 'comparisons')
    $dir = New-PlainDirectory (Join-Path $comparisons (New-SessionId))
    $image = Join-Path $dir 'Comparison.png'
    $file = Join-Path $dir 'Comparison.json'
    Write-ComparisonSheet $image $comparison $left.paths.preview $right.paths.preview
    Write-JsonFile $file $comparison
    @{ comparison = $comparison; preview = $image; report = $file }
}
