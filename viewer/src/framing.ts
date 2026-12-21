import { Box3, Matrix4, Mesh, Object3D, Vector3 } from 'three'

// The glTF export reflects recipe Z. The top view looks down with -Z up
// the screen, just like AgentArt's Blender plan (recipe +Z points up).
export const directions = {
  free: new Vector3(0.7, 0.46, -1),
  front: new Vector3(0, 0, -1),
  side: new Vector3(1, 0, 0),
  back: new Vector3(0, 0, 1),
  top: new Vector3(0, 1, 1e-6),
}
export type View = keyof typeof directions

export function measure(root: Object3D | Object3D[], direction: Vector3) {
  // Measure actual projected vertices, not the corners of a world-space box.
  // A narrow diagonal asset can otherwise occupy a tiny part of the viewport.
  const rotation = new Matrix4().lookAt(direction, new Vector3(), new Vector3(0, 1, 0))
  const inverse = rotation.clone().transpose()
  const box = new Box3()
  const point = new Vector3()
  let triangles = 0
  function include(mesh: Object3D) {
    if (!(mesh instanceof Mesh)) return
    const positions = mesh.geometry.getAttribute('position')
    const matrix = new Matrix4().multiplyMatrices(inverse, mesh.matrixWorld)
    for (let i = 0; i < positions.count; ++i) {
      box.expandByPoint(mesh.getVertexPosition(i, point).applyMatrix4(matrix))
    }
    triangles += (mesh.geometry.index?.count ?? positions.count) / 3
  }
  for (const model of Array.isArray(root) ? root : [root]) {
    model.updateMatrixWorld(true)
    model.traverseVisible(include)
  }
  const target = box.getCenter(new Vector3()).applyMatrix4(rotation)
  const extent = box.getSize(new Vector3())
  const span = extent.length()
  if (!Number.isFinite(span) || !span) throw new Error('模型没有可显示的网格')
  return { target, extent, span, triangles }
}

export function unitsPerPixel(extent: Vector3, width: number, height: number) {
  const minimum = extent.length() * 0.12
  return 1.12 * Math.max(
    Math.max(minimum, extent.x) / Math.max(1, width),
    Math.max(minimum, extent.y) / Math.max(1, height),
  )
}

export function dimensionsLabel(size: number[]) {
  const longest = Math.max(...size)
  const [factor, unit] = longest >= 1 ? [1, 'm'] : longest >= 0.1 ? [100, 'cm'] : [1000, 'mm']
  return size.map(n => Number((n * factor).toPrecision(4))).join(' × ') + ' ' + unit
}
