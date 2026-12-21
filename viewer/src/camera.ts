import { OrthographicCamera, Vector3 } from 'three'
import { directions, measure, unitsPerPixel, type View } from './framing.ts'

export interface Framing {
  extent: Vector3
  view: View
}

export function applyFrame(camera: OrthographicCamera, target: Vector3,
  frame: ReturnType<typeof measure>, eye: Vector3) {
  camera.near = frame.span * .01
  camera.far = frame.span * 8
  camera.zoom = 1
  camera.position.copy(frame.target).addScaledVector(eye.clone().normalize(), frame.span * 3)
  target.copy(frame.target)
}

// One world scale for A and B. Only a fit or a preset changes the reference
// extent. In particular a larger replacement model should actually look larger.
export function project(camera: OrthographicCamera, extent: Vector3,
  width: number, height: number, side: number, upper: number, lower: number) {
  const unit = unitsPerPixel(extent, width - 2 * side, height - upper - lower)
  const offset = (upper - lower) / 2 * camera.zoom
  camera.left = -width * .5 * unit
  camera.right = width * .5 * unit
  camera.top = (height * .5 + offset) * unit
  camera.bottom = (-height * .5 + offset) * unit
  camera.updateProjectionMatrix()
}

export function snapshot(camera: OrthographicCamera, target: Vector3, frame: Framing) {
  return {
    eye: camera.position.toArray(), target: target.toArray(), zoom: camera.zoom,
    extent: frame.extent.toArray(), view: frame.view,
  }
}

export function restoreCamera(camera: OrthographicCamera, target: Vector3, raw: string | null): Framing | undefined {
  if (!raw) return
  try {
    const saved = JSON.parse(raw)
    const vector = (v: unknown) => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite)
    if (!vector(saved.eye) || !vector(saved.target) || !vector(saved.extent) ||
        !Number.isFinite(saved.zoom) || saved.zoom < .1 || saved.zoom > 20 ||
        !Object.hasOwn(directions, saved.view)) return
    const extent = new Vector3().fromArray(saved.extent)
    const span = extent.length()
    if (!span || !Number.isFinite(span) || saved.extent.some((n: number) => n < 0) ||
        new Vector3().fromArray(saved.eye).equals(new Vector3().fromArray(saved.target))) return
    camera.near = span * .01
    camera.far = span * 8
    camera.position.fromArray(saved.eye)
    target.fromArray(saved.target)
    camera.zoom = saved.zoom
    return { extent, view: saved.view }
  } catch { return }
}
