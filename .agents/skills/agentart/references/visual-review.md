# Review the rendered object

Open the successful build's `artifacts.preview` with the image viewer. Inspect
individual `artifacts.views` at full resolution for fine detail. Check what is
visible against the brief and use the report to test quantitative constraints.

- Read the silhouette at thumbnail size. Is the focal feature recognizable?
  Check side thickness, front and back, joins, floating pieces, clipping and
  negative space. In a lantern, check whether posts hide the luminous core.
- Check contrast between materials and the placement of UV artwork. For
  distracting surfaces try `session build $s -Clay -Json`. This makes a new
  revision with matte images and a colored GLB. Restore the intended material
  for delivery. For maps try `-Layout overview -Reframe`.
- Check dimensions in metres, mount positions and warnings. Source vertices
  and exported vertices differ at hard edges and UV seams. Clean topology
  alone says little about fit, intersections or aesthetics.
- Refine specific problems. Keep a useful baseline and explain consequential
  edits. Use the inherited frame to show a size change. Use `-Reframe` if the
  model no longer fits, then compare only with compatible framing.

```powershell
$diff = & $aa session compare $s $before $after -Json | ConvertFrom-Json
if (!$diff.ok) { throw $diff.error }
$diff.preview
$diff.comparison.framing
$diff.comparison.materials.textures
```

View the comparison PNG. Deltas are B minus A. When `comparable` is false,
use the dimensions and read `reasons` before drawing conclusions from scale.
For a pure recolor, check the image, unchanged bounds, triangle count and
attachment transforms. Look for `changed.BaseColor` and check `Emission`
and `MetallicSmoothness` separately. A map in `unknown` lacks comparable
content. Confirm emission visually and in the GLB if needed.
