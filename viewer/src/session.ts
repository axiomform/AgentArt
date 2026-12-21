export interface ModelInfo {
  name: string
  live: boolean
  revision: number | null
  dimensions: { width: number, height: number, depth: number } | null
  triangles: number | null
  vertices: number | null
  variant: string | null
  textures: Record<string, string | null>
  mounts: { name: string, position: [number, number, number] }[]
  warnings: string[]
  bind_pose: boolean
  overview: boolean
  preview: boolean
}

export interface Revision {
  number: number
  parent: number | null
  message: string
  created_utc: string
  unavailable?: boolean
}

export interface Session {
  session_id: string
  current: number
  status: 'running' | 'failed' | 'ready'
  revisions: Revision[]
}

// B is the main model. A stays fixed during builds unless a restore makes
// it identical to B. Browsing history never modifies the session on disk.
export interface Selection {
  a: number | null
  b: number
  follow: boolean
}

type Action = 'poll' | 'follow' | 'compare' | { a: number } | { b: number }

export function select(session: Session, previous?: Selection, action: Action = 'poll'): Selection {
  const { current, revisions } = session
  const valid = (n?: number | null) => revisions.some(r => r.number === n && !r.unavailable)
  let { a, b, follow } = previous ?? { a: null, b: current, follow: true }
  if (action === 'follow') follow = true
  if (typeof action === 'object') {
    if ('b' in action && valid(action.b)) {
      b = action.b
      follow = b === current
    }
    if ('a' in action && valid(action.a) && action.a !== b) a = action.a
  }
  if (follow || !valid(b)) {
    b = current
    follow = true
  }
  const compare = action === 'compare' ? a === null : a !== null
  if (!compare) return { a: null, b, follow }
  if (!valid(a) || a === b) {
    const parent = revisions.find(r => r.number === b)?.parent
    const other = [previous?.b, parent, ...revisions.map(r => r.number).reverse()]
    a = other.find(n => n !== b && valid(n)) ?? null
  }
  return { a, b, follow }
}

export function revisionPath(number: number) {
  return './revisions/' + number + '/'
}

export async function resource(path: string, signal?: AbortSignal) {
  const response = await fetch(path, { signal, cache: 'no-store' })
  if (!response.ok) throw new Error('无法读取预览资源，请检查会话或重新运行 agentart view。')
  return response
}

// Stage every missing asset before replacing either side. GLTF parsing can
// finish after a request was aborted, so dispose late results as well.
export function modelSlots<T extends { dispose(): void }>(
  load: (key: string, signal: AbortSignal) => Promise<T>,
) {
  let current = new Map<string, T>()
  let pending: AbortController | undefined
  return async (keys: string[]) => {
    pending?.abort()
    const controller = new AbortController()
    pending = controller
    const fresh = keys.filter(key => !current.has(key))
    const results = await Promise.allSettled(fresh.map(key => load(key, controller.signal)))
    const failure = results.find(r => r.status === 'rejected')
    if (controller.signal.aborted || failure) {
      for (const result of results) if (result.status === 'fulfilled') result.value.dispose()
      if (controller.signal.aborted) return
      throw failure!.reason
    }
    const next = new Map<string, T>()
    for (const key of keys) {
      const asset = current.get(key)
      if (asset) next.set(key, asset)
    }
    results.forEach((r, i) => { if (r.status === 'fulfilled') next.set(fresh[i], r.value) })
    for (const [key, asset] of current) if (!next.has(key)) asset.dispose()
    current = next
    return keys.map(key => next.get(key)!)
  }
}
