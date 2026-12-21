import {
  Box3, CanvasTexture, DirectionalLight, HemisphereLight, Matrix4, Mesh,
  MeshBasicMaterial, MeshStandardMaterial, Object3D, PlaneGeometry, PMREMGenerator,
  Scene, SRGBColorSpace, Vector3, WebGLRenderer, DoubleSide,
} from 'three'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'

const lights = {
  studio: { key: 0xfff4e4, rim: 0xd6e7ff, power: 2.1, environment: 0.82 },
  warm:   { key: 0xffb666, rim: 0xffdeb9, power: 3.2, environment: 0.52 },
  cool:   { key: 0xb4daff, rim: 0x68abff, power: 2.6, environment: 0.68 },
}
export type Lighting = keyof typeof lights
export type Mode = 'original' | 'clay' | 'wire'

export function studioLighting(renderer: WebGLRenderer, scene: Scene, camera: Object3D) {
  // A local room provides reflections for metal without a remote HDR file.
  const environment = new RoomEnvironment()
  const pmrem = new PMREMGenerator(renderer)
  scene.environment = pmrem.fromScene(environment).texture
  pmrem.dispose()
  environment.dispose()

  const key = new DirectionalLight()
  const rim = new DirectionalLight()
  key.position.set(-3, 4, 3)
  rim.position.set(3, 2, -3)
  // All three lights track the camera when inspecting the back and underside.
  camera.add(key, rim, key.target, rim.target, new HemisphereLight(0xdceaff, 0xffead8, 0.42))
  scene.add(camera)
  return (preset: Lighting) => {
    const values = lights[preset]
    key.color.setHex(values.key)
    rim.color.setHex(values.rim)
    key.intensity = values.power
    rim.intensity = values.power * 0.75
    scene.environmentIntensity = values.environment
  }
}

export function surfaceModes(root: Object3D) {
  const clay = new MeshStandardMaterial({
    color: 0xacb0b7, roughness: 0.82, side: DoubleSide,
  })
  const fill = new MeshBasicMaterial({
    color: 0xc1d5df, side: DoubleSide, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1,
  })
  const wire = new MeshBasicMaterial({ color: 0x152433, wireframe: true })
  const meshes: Mesh[] = []
  root.traverse(node => { if (node instanceof Mesh) meshes.push(node) })
  const parts = meshes.map(mesh => {
    const edges = new Mesh(mesh.geometry, wire)
    edges.visible = false
    mesh.add(edges)
    return { mesh, material: mesh.material, edges }
  })
  function apply(mode: Mode) {
    for (const part of parts) {
      part.edges.visible = mode === 'wire'
      part.mesh.material = mode === 'original' ? part.material : mode === 'clay' ? clay : fill
    }
  }
  return {
    apply,
    dispose() {
      apply('original')
      for (const { mesh, edges } of parts) mesh.remove(edges)
      for (const material of [clay, fill, wire]) material.dispose()
    },
  }
}

// A fading floor grid and soft contact mark are only visible from above.
export function studioFloor(bounds: Box3) {
  const size = bounds.getSize(new Vector3())
  const span = Math.max(size.x, size.y, size.z)
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 1024
  const ctx = canvas.getContext('2d')!
  ctx.translate(512, 512)
  ctx.strokeStyle = 'rgba(143, 167, 191, .16)'
  ctx.lineWidth = 1.0
  ctx.beginPath()
  for (let i = -512; i <= 512; i += 32) {
    ctx.moveTo(i, -512)
    ctx.lineTo(i, 512)
    ctx.moveTo(-512, i)
    ctx.lineTo(512, i)
  }
  ctx.stroke()
  const fade = ctx.createRadialGradient(0, 0, 70, 0, 0, 510)
  fade.addColorStop(0, '#000')
  fade.addColorStop(1, 'transparent')
  ctx.globalCompositeOperation = 'destination-in'
  ctx.fillStyle = fade
  ctx.fillRect(-512, -512, 1024, 1024)
  ctx.globalCompositeOperation = 'source-over'
  ctx.scale(Math.max(size.x / span, .2), Math.max(size.z / span, .2))
  const shadow = ctx.createRadialGradient(0, 0, 0, 0, 0, 152)
  shadow.addColorStop(0, '#05091394')
  shadow.addColorStop(.52, '#070b152b')
  shadow.addColorStop(1, '#070b1500')
  ctx.fillStyle = shadow
  ctx.fillRect(-152, -152, 304, 304)
  const map = new CanvasTexture(canvas)
  map.colorSpace = SRGBColorSpace
  const plane = new Mesh(new PlaneGeometry(span * 4, span * 4),
    new MeshBasicMaterial({ map, transparent: true, depthWrite: false, toneMapped: false }))
  plane.rotation.x = -Math.PI / 2
  bounds.getCenter(plane.position)
  plane.position.y = bounds.min.y - span * .004
  return plane
}

const axes = [
  { label: 'X', direction: new Vector3(1, 0, 0), color: '#ff9998' },
  { label: 'Y', direction: new Vector3(0, 1, 0), color: '#85e8bb' },
  { label: 'Z', direction: new Vector3(0, 0, -1), color: '#91c2ff' },
]
export function drawAxes(canvas: HTMLCanvasElement, view: Matrix4) {
  if (!canvas.clientWidth) return
  const ctx = canvas.getContext('2d')!
  ctx.setTransform(2, 0, 0, 2, 78, 78)
  ctx.clearRect(-39, -39, 78, 78)
  ctx.lineWidth = 1.5
  ctx.font = 'bold 10px system-ui'
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  const projected = axes.map(axis => ({ ...axis, p: axis.direction.clone().transformDirection(view) }))
  for (const { label, color, p } of projected.sort((a, b) => a.p.z - b.p.z)) {
    const x = 27 * p.x, y = -27 * p.y
    ctx.strokeStyle = ctx.fillStyle = color
    ctx.beginPath()
    ctx.moveTo(0, 0)
    ctx.lineTo(x, y)
    ctx.stroke()
    ctx.beginPath()
    ctx.arc(x, y, 8, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#15212b'
    ctx.fillText(label, x, y + .6)
  }
}
