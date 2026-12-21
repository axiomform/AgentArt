import { loadAsset } from './assets.ts'
import { describe } from './inspection.ts'
import { createStage } from './stage.ts'
import {
  modelSlots, resource, revisionPath, select, type ModelInfo, type Selection, type Session,
} from './session.ts'

const element = (id: string) => document.getElementById(id)!
const historyBar = element('history')
const follow = element('follow')
const compare = element('compare') as HTMLButtonElement
const a = element('a') as HTMLSelectElement
const b = element('b') as HTMLSelectElement
const notice = element('notice')
const status = element('status')
const slots = modelSlots(loadAsset)
let first: ModelInfo
let session: Session
let selected: Selection
let displayed: Selection | undefined
let show: ReturnType<typeof createStage>
let offline = false
let loading = false
let failed = ''

function unavailable(error: unknown) {
  console.error(error)
  element('tools').hidden = true
  status.hidden = false
  status.textContent = error instanceof Error ? error.message : '无法显示三维模型'
  if (first?.preview) {
    const img = new Image()
    img.alt = 'Blender 四视图'
    img.src = displayed ? revisionPath(displayed.b) + 'Preview.png' : './Preview.png'
    status.append(img)
  }
}

function updateNotice() {
  const state = session?.status
  const message = offline ? '暂时无法同步会话，正在重试。若链接已失效，请重新运行 agentart view。'
    : loading && displayed ? '正在载入版本…'
    : failed || (state === 'failed' ? '上次构建失败，仍显示已发布的版本。'
      : state === 'running' ? '正在构建新版本…' : '')
  notice.hidden = !message
  notice.textContent = message
  notice.classList.toggle('warning', Boolean(offline || failed || state === 'failed'))
}

function historyOptions() {
  for (const menu of [a, b]) {
    menu.replaceChildren()
    for (const r of [...session.revisions].reverse()) {
      const message = r.unavailable ? '不可用' : r.message || '未填写说明'
      const option = new Option('R' + r.number + ' · ' + message, String(r.number))
      option.disabled = Boolean(r.unavailable)
      if (r.unavailable) option.dataset.unavailable = 'true'
      option.title = message
      menu.add(option)
    }
  }
  compare.disabled = session.revisions.filter(r => !r.unavailable).length < 2
  compare.title = compare.disabled ? '发布两个版本后可对比' : '同步视角对比两个版本'
}

function updateMenu() {
  const split = selected.a !== null
  historyBar.hidden = false
  historyBar.classList.toggle('comparing', split)
  element('baseline').hidden = element('current-label').hidden = !split
  compare.setAttribute('aria-pressed', String(split))
  compare.querySelector('span')!.textContent = split ? '结束对比' : '对比'
  follow.setAttribute('aria-pressed', String(selected.follow))
  follow.textContent = (selected.follow ? '实时 R' : '跟随 R') + session.current
  b.value = String(selected.b)
  a.value = String(selected.a)
  for (const option of Array.from(a.options)) {
    option.disabled = option.value === b.value || !!option.dataset.unavailable
  }
  for (const menu of [a, b]) menu.title = menu.selectedOptions[0]?.text ?? ''
}

async function display(next: Selection) {
  const previous = selected
  selected = next
  updateMenu()
  if (loading && previous?.a === next.a && previous.b === next.b) return
  if (!loading && displayed?.a === next.a && displayed.b === next.b) {
    failed = ''
    displayed = selected
    updateNotice()
    return
  }
  loading = true
  failed = ''
  updateNotice()
  const paths = next.a === null ? [revisionPath(next.b)] : [revisionPath(next.a), revisionPath(next.b)]
  try {
    const assets = await slots(paths)
    if (!assets) return // A newer request owns the UI.
    displayed = selected
    describe(assets, session)
    show(assets)
  } catch (error) {
    console.error(error)
    failed = '版本读取失败，请检查版本文件。'
    if (displayed) {
      selected = displayed
      updateMenu()
    } else unavailable(error)
  }
  loading = false
  updateNotice()
}

async function start() {
  first = await (await resource('./model.json')).json()
  describe([{ meta: first, path: './' }])
  const fullscreen = element('fullscreen')
  fullscreen.hidden = !document.fullscreenEnabled
  fullscreen.onclick = () => {
    if (document.fullscreenElement) void document.exitFullscreen()
    else void document.documentElement.requestFullscreen()
  }
  document.onfullscreenchange = () => {
    fullscreen.title = document.fullscreenElement ? '退出全屏' : '全屏'
    fullscreen.setAttribute('aria-label', fullscreen.title)
  }
  if (!first.live) {
    setInterval(() => {
      if (!document.hidden) void fetch('./model.json', { method: 'HEAD' }).catch(() => {})
    }, 60000)
    show = createStage(undefined, unavailable)
    const assets = await slots(['./'])
    if (assets) {
      describe(assets)
      show(assets)
    }
    return
  }

  compare.onclick = () => void display(select(session, selected, 'compare'))
  follow.onclick = () => void display(select(session, selected, 'follow'))
  a.onchange = () => void display(select(session, selected, { a: Number(a.value) }))
  b.onchange = () => void display(select(session, selected, { b: Number(b.value) }))
  let timer = 0
  let polling = false
  async function poll() {
    if (polling) return
    polling = true
    clearTimeout(timer)
    try {
      const response = await resource('./state.json', AbortSignal.timeout(8000))
      const index: Session = await response.json()
      const changed = !session || session.current !== index.current || session.revisions.length !== index.revisions.length
      session = index
      offline = false
      if (!show) show = createStage(session.session_id, unavailable)
      if (changed) historyOptions()
      // Retry a failed live update, but don't reset the menus or dismiss a
      // history error every poll when the last good model is already current.
      if (changed || !displayed || (failed && selected.follow && displayed.b !== index.current)) {
        void display(select(session, selected))
      }
    } catch (error) {
      if (session && !show) {
        document.removeEventListener('visibilitychange', onVisibility)
        unavailable(error)
        return
      }
      offline = true
    } finally {
      polling = false
      updateNotice()
    }
    timer = window.setTimeout(poll, document.hidden ? 30000 : 1500)
  }
  function onVisibility() { if (!document.hidden) void poll() }
  document.addEventListener('visibilitychange', onVisibility)
  await poll()
}

start().catch(unavailable)
