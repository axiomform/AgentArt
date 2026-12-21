import {
  MathUtils, NeutralToneMapping, OrthographicCamera, Scene, SRGBColorSpace, Vector3, WebGLRenderer,
} from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { Asset } from './assets.ts'
import { applyFrame, project, restoreCamera, snapshot, type Framing } from './camera.ts'
import { directions, measure, type View } from './framing.ts'
import { drawAxes, studioLighting, type Lighting, type Mode } from './studio.ts'

const element = (id: string) => document.getElementById(id)!
function pressed(group: string, value: string) {
  for (const button of document.querySelectorAll<HTMLButtonElement>('[data-' + group + ']')) {
    button.setAttribute('aria-pressed', String(button.dataset[group] === value))
  }
}

export function createStage(sessionId: string | undefined, unavailable: (reason: Error) => void) {
  const viewport = element('viewport') as HTMLCanvasElement
  const axes = element('axes') as HTMLCanvasElement
  const tools = element('tools')
  const stage = element('stage')
  const main = document.querySelector('main')!
  const context = viewport.getContext('webgl2', { alpha: true, antialias: true })
  if (!context) throw new Error('当前环境不支持 WebGL 2，请换用支持硬件加速的浏览器。')
  const renderer = new WebGLRenderer({ canvas: viewport, context, alpha: true, antialias: true })
  renderer.outputColorSpace = SRGBColorSpace
  renderer.toneMapping = NeutralToneMapping
  viewport.addEventListener('webglcontextlost', () => unavailable(new Error('图形上下文已丢失，请刷新页面。')))

  const scene = new Scene()
  const camera = new OrthographicCamera()
  const controls = new OrbitControls(camera, viewport)
  controls.minZoom = .1
  controls.maxZoom = 20
  controls.rotateSpeed = .65
  controls.autoRotateSpeed = 1.5
  const lighting = studioLighting(renderer, scene, camera)
  lighting('studio')
  const spin = element('spin')
  const selector = element('lighting') as HTMLSelectElement
  const storageKey = sessionId && 'agentart.camera.' + sessionId
  let frame: Framing
  let assets: Asset[] = []
  let mode: Mode = 'original'
  let requested = false
  let last = 0
  let panes: { x: number, y: number, w: number, h: number }[] = []
  let labels: { node: HTMLElement, point: Vector3, index: number }[] = []
  const direction = new Vector3()
  const screen = new Vector3()
  function saveCamera() {
    if (!storageKey || !frame) return
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(snapshot(camera, controls.target, frame)))
    } catch { /* Storage may be disabled. Live updates still share this camera. */ }
  }
  function invalidate() {
    if (!requested) requestAnimationFrame(render)
    requested = true
  }
  function render(now: number) {
    requested = false
    if (!assets.length || !panes.length) return
    if (controls.autoRotate) {
      controls.update(Math.min((now - last) / 1000, .1))
      invalidate()
    }
    last = now
    // One canvas, camera, lighting setup and controls for both scissored views.
    renderer.setScissorTest(true)
    panes.forEach(({ x, y, w, h }, index) => {
      const { root, floor } = assets[index]
      renderer.setViewport(x, viewport.clientHeight - y - h, w, h)
      renderer.setScissor(x, viewport.clientHeight - y - h, w, h)
      scene.add(root, floor)
      renderer.render(scene, camera)
      scene.remove(root, floor)
    })
    renderer.setScissorTest(false)
    drawAxes(axes, camera.matrixWorldInverse)
    if (frame.view !== 'free' && camera.getWorldDirection(direction).dot(directions[frame.view]) > -.99999) {
      frame.view = 'free'
      pressed('view', frame.view)
    }
    for (const { node, point, index } of labels) {
      screen.copy(point).project(camera)
      const { x, y, w, h } = panes[index]
      node.hidden = Math.max(Math.abs(screen.x), Math.abs(screen.y), Math.abs(screen.z)) > 1
      node.style.left = x + (.5 + .5 * screen.x) * w + 'px'
      node.style.top = y + (.5 - .5 * screen.y) * h + 'px'
      node.classList.toggle('flip', screen.x > 0)
    }
  }

  function resize() {
    if (!assets.length || !frame) return
    const { clientWidth: width, clientHeight: height } = viewport
    if (!width || !height) return
    const top = viewport.getBoundingClientRect().top
    const upper = element('views').getBoundingClientRect().bottom - top
    const lower = height - (element('appearance').getBoundingClientRect().top - top)
    const side = element('navigation').getBoundingClientRect().width + 12
    const split = assets.length === 2
    const stacked = split && width < 680 && height > width
    const w = split && !stacked ? Math.floor(width / 2) : width
    const h = stacked ? Math.max(1, Math.floor((height - upper - lower) / 2)) : height
    panes = assets.map((_, i) => ({ x: stacked ? 0 : w * i, y: stacked ? upper + i * h : 0, w, h }))
    stage.classList.toggle('stacked', stacked)
    stage.classList.toggle('split', split)
    stage.style.setProperty('--division', stacked ? upper + h + 'px' : w + 'px')
    stage.style.setProperty('--labels-top', upper + 6 + 'px')
    project(camera, frame.extent, w, h, Math.min(side, w * .22), stacked ? 0 : upper, stacked ? 0 : lower)
    const ratio = MathUtils.clamp(window.devicePixelRatio, 1.5, 2)
    if (ratio !== renderer.getPixelRatio()) renderer.setPixelRatio(ratio)
    if (viewport.width !== Math.floor(width * ratio) || viewport.height !== Math.floor(height * ratio)) {
      renderer.setSize(width, height, false)
    }
    invalidate()
  }

  function rotate(enabled: boolean) {
    controls.autoRotate = enabled
    spin.setAttribute('aria-pressed', String(enabled))
    invalidate()
  }
  function fit(eye: Vector3, view: View) {
    rotate(false)
    const result = measure(assets.map(a => a.root), eye)
    frame = { extent: result.extent, view }
    applyFrame(camera, controls.target, result, eye)
    controls.update()
    pressed('view', view)
    resize()
    saveCamera()
  }
  function initial() { return assets.at(-1)!.meta.overview ? new Vector3(.7, 1.45, -1) : directions.free }
  function fitCurrent() { fit(camera.position.clone().sub(controls.target), frame.view) }
  function zoom(factor: number) {
    camera.zoom = MathUtils.clamp(camera.zoom * factor, controls.minZoom, controls.maxZoom)
    resize()
    saveCamera()
  }
  controls.addEventListener('change', invalidate)
  controls.addEventListener('start', () => rotate(false))
  controls.addEventListener('end', () => {
    if (frame) {
      resize()
      saveCamera()
    }
  })
  window.addEventListener('pagehide', saveCamera)
  spin.onclick = () => rotate(!controls.autoRotate)
  element('fit').onclick = fitCurrent
  element('zoom-in').onclick = () => zoom(1.25)
  element('zoom-out').onclick = () => zoom(.8)
  window.addEventListener('keydown', event => {
    if (!frame || document.querySelector('dialog[open]') || event.ctrlKey || event.altKey ||
        event.metaKey || event.target instanceof HTMLSelectElement) return
    if (event.key.toLowerCase() === 'f') fitCurrent()
  })
  tools.addEventListener('click', event => {
    const button = (event.target as Element).closest('button')
    if (!button) return
    const { view, mode: next, bg } = button.dataset
    if (view) fit(view === 'free' ? initial() : directions[view as View], view as View)
    if (next) {
      mode = next as Mode
      pressed('mode', mode)
      assets.forEach(a => a.setMode(mode))
    }
    if (bg) {
      pressed('bg', bg)
      main.dataset.background = bg
      assets.forEach(a => { a.floor.visible = bg !== 'black' })
    }
    invalidate()
  })
  selector.onchange = () => {
    lighting(selector.value as Lighting)
    invalidate()
  }
  const mounts = element('mounts')
  mounts.onclick = () => {
    const show = mounts.getAttribute('aria-pressed') !== 'true'
    mounts.setAttribute('aria-pressed', String(show))
    element('markers').hidden = !show
    invalidate()
  }
  new ResizeObserver(resize).observe(stage)

  return (models: Asset[]) => {
    const first = !assets.length
    assets = models
    labels = []
    const markers = element('markers')
    markers.replaceChildren()
    assets.forEach((asset, index) => {
      asset.setMode(mode)
      asset.floor.visible = main.dataset.background !== 'black'
      for (const { name, position: [x, y, z] } of asset.meta.mounts) {
        const node = document.createElement('span')
        node.textContent = name
        markers.append(node)
        labels.push({ node, point: new Vector3(x, y, -z), index })
      }
    })
    mounts.hidden = !labels.length
    tools.hidden = false
    element('status').hidden = true
    if (first) {
      let restored
      try {
        if (storageKey) restored = restoreCamera(camera, controls.target, sessionStorage.getItem(storageKey))
      } catch { /* Disabled storage */ }
      if (!restored) return fit(initial(), 'free')
      frame = restored
      controls.update()
      pressed('view', frame.view)
    }
    resize()
  }
}
