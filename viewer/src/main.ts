import {
  Box3, LoadingManager, MathUtils, NeutralToneMapping, OrthographicCamera,
  Scene, SRGBColorSpace, Vector3, WebGLRenderer,
} from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { dimensionsLabel, directions, measure, unitsPerPixel, type View } from './framing.ts'
import { drawAxes, studioFloor, studioLighting, surfaceModes, type Lighting, type Mode } from './studio.ts'

interface ModelInfo {
  name: string
  revision: number | null
  dimensions: { width: number, height: number, depth: number } | null
  triangles: number | null
  bind_pose: boolean
  overview: boolean
  preview: boolean
}

const element = (id: string) => document.getElementById(id)!
const viewport = element('viewport') as HTMLCanvasElement
const axes = element('axes') as HTMLCanvasElement
const status = element('status')
const tools = element('tools')
const dialog = document.querySelector('dialog')!
const fullscreen = element('fullscreen')
let info: ModelInfo | undefined

async function resource(path: string) {
  const response = await fetch(path)
  if (!response.ok) throw new Error('无法读取模型资源，请重新运行 agentart view。')
  return response
}

function pressed(group: string, value: string) {
  for (const button of document.querySelectorAll<HTMLButtonElement>('[data-' + group + ']')) {
    button.setAttribute('aria-pressed', String(button.dataset[group] === value))
  }
}

function showStats(meta: ModelInfo, bounds?: Box3, count?: number) {
  const dims = meta.dimensions
  const size = dims ? [dims.width, dims.height, dims.depth] : bounds?.getSize(new Vector3()).toArray()
  const triangles = meta.triangles ?? count
  if (size) element('dimensions').textContent = dimensionsLabel(size)
  if (triangles) element('triangles').textContent = triangles.toLocaleString('zh-CN') + ' 三角面'
}

function unavailable(error: unknown) {
  console.error(error)
  tools.hidden = true
  status.hidden = false
  status.textContent = error instanceof Error ? error.message : '无法显示三维模型'
  if (info?.preview) {
    const img = new Image()
    img.alt = 'Blender 四视图'
    img.src = './Preview.png'
    status.append(img)
  }
}

async function openModel(meta: ModelInfo) {
  const context = viewport.getContext('webgl2', { alpha: true, antialias: true })
  if (!context) throw new Error('当前环境不支持 WebGL 2，请换用支持硬件加速的浏览器。')
  const renderer = new WebGLRenderer({ canvas: viewport, context, alpha: true, antialias: true })
  renderer.outputColorSpace = SRGBColorSpace
  renderer.toneMapping = NeutralToneMapping
  viewport.addEventListener('webglcontextlost', () => unavailable(new Error('图形上下文已丢失，请刷新页面。')))

  const manager = new LoadingManager()
  manager.setURLModifier(url => {
    if (!url.startsWith('blob:') && !url.startsWith('data:')) throw new Error('请使用内嵌资源的 GLB 模型。')
    return url
  })
  const buffer = await (await resource('./Model.glb')).arrayBuffer()
  const model = await new GLTFLoader(manager).parseAsync(buffer, '')
  const root = model.scene
  const scene = new Scene()
  const camera = new OrthographicCamera()
  const controls = new OrbitControls(camera, viewport)
  controls.minZoom = 0.1
  controls.maxZoom = 20
  controls.rotateSpeed = 0.65
  controls.autoRotateSpeed = 1.5

  const initial = meta.overview ? new Vector3(0.7, 1.45, -1) : directions.free
  let frame = measure(root, initial)
  const bounds = new Box3().setFromObject(root, true)
  showStats(meta, bounds, frame.triangles)
  const floor = studioFloor(bounds)
  const lighting = studioLighting(renderer, scene, camera)
  const setMode = surfaceModes(root)
  lighting('studio')
  scene.add(root, floor)

  let requested = false
  let last = 0
  let active: View = 'free'
  const direction = new Vector3()
  function invalidate() {
    if (!requested) requestAnimationFrame(render)
    requested = true
  }
  function render(now: number) {
    requested = false
    if (controls.autoRotate) {
      controls.update(Math.min((now - last) / 1000, .1))
      invalidate()
    }
    last = now
    renderer.render(scene, camera)
    drawAxes(axes, camera.matrixWorldInverse)
    if (active !== 'free' && camera.getWorldDirection(direction).dot(directions[active]) > -.99999) {
      active = 'free'
      pressed('view', active)
    }
  }

  // Keep the model between the two floating toolbars, including when the
  // appearance controls wrap onto a second row in the Codex side pane.
  function resize() {
    const { width, height, top } = viewport.getBoundingClientRect()
    const upper = element('views').getBoundingClientRect().bottom - top
    const lower = element('appearance').getBoundingClientRect().top - top
    const side = element('navigation').getBoundingClientRect().width + 12
    const unit = unitsPerPixel(frame.extent, width - 2 * side, lower - upper)
    const center = (upper + lower) / 2
    camera.left = -width * .5 * unit
    camera.right = width * .5 * unit
    camera.top = center * unit
    camera.bottom = (center - height) * unit
    camera.updateProjectionMatrix()
    renderer.setPixelRatio(MathUtils.clamp(window.devicePixelRatio, 1.5, 2))
    renderer.setSize(width, height, false)
    invalidate()
  }

  const spin = element('spin')
  function rotate(enabled: boolean) {
    controls.autoRotate = enabled
    spin.setAttribute('aria-pressed', String(enabled))
    invalidate()
  }
  function fit(eye: Vector3) {
    rotate(false)
    frame = measure(root, eye)
    camera.near = frame.span * .01
    camera.far = frame.span * 8
    camera.zoom = 1
    camera.position.copy(frame.target).addScaledVector(eye.clone().normalize(), frame.span * 3)
    controls.target.copy(frame.target)
    controls.update()
    resize()
  }
  function fitCurrent() { fit(camera.position.clone().sub(controls.target)) }
  function zoom(factor: number) {
    camera.zoom = MathUtils.clamp(camera.zoom * factor, controls.minZoom, controls.maxZoom)
    camera.updateProjectionMatrix()
    invalidate()
  }
  controls.addEventListener('change', invalidate)
  controls.addEventListener('start', () => rotate(false))
  spin.onclick = () => rotate(!controls.autoRotate)
  element('fit').onclick = fitCurrent
  element('zoom-in').onclick = () => zoom(1.25)
  element('zoom-out').onclick = () => zoom(.8)
  window.addEventListener('keydown', event => {
    if (dialog.open || event.ctrlKey || event.altKey || event.metaKey || event.target instanceof HTMLSelectElement) return
    if (event.key.toLowerCase() === 'f') fitCurrent()
  })
  tools.addEventListener('click', event => {
    const button = (event.target as Element).closest('button')
    if (!button) return
    const { view, mode, bg } = button.dataset
    if (view) {
      active = view as View
      pressed('view', view)
      fit(active === 'free' ? initial : directions[active])
    }
    if (mode) {
      pressed('mode', mode)
      setMode(mode as Mode)
    }
    if (bg) {
      pressed('bg', bg)
      document.querySelector('main')!.dataset.background = bg
      floor.visible = bg !== 'black'
    }
    invalidate()
  })
  const selector = element('lighting') as HTMLSelectElement
  selector.onchange = () => {
    lighting(selector.value as Lighting)
    invalidate()
  }
  tools.hidden = false
  status.hidden = true
  new ResizeObserver(resize).observe(element('stage'))
  fit(initial)
}

async function start() {
  info = await (await resource('./model.json')).json() as ModelInfo
  document.title = info.name + ' · AgentArt'
  element('name').textContent = element('name').title = info.name
  if (info.revision) {
    element('revision').hidden = false
    element('revision').textContent = 'R' + info.revision
  }
  element('pose').hidden = !info.bind_pose
  showStats(info)
  if (info.preview) {
    element('sheet').hidden = false
    dialog.querySelector('img')!.src = './Preview.png'
    element('sheet').onclick = () => dialog.showModal()
    dialog.onclick = event => { if (event.target === dialog) dialog.close() }
  }
  fullscreen.hidden = !document.fullscreenEnabled
  fullscreen.onclick = () => {
    if (document.fullscreenElement) void document.exitFullscreen()
    else void document.documentElement.requestFullscreen()
  }
  document.onfullscreenchange = () => {
    fullscreen.title = document.fullscreenElement ? '退出全屏' : '全屏'
    fullscreen.setAttribute('aria-label', fullscreen.title)
  }

  // Keep the read-only snapshot available while the user is inspecting it.
  setInterval(() => {
    if (!document.hidden) void fetch('./model.json', { method: 'HEAD' }).catch(() => {})
  }, 60000)
  await openModel(info)
}

start().catch(unavailable)
