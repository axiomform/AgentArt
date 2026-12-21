import { test } from 'node:test'
import assert from 'node:assert/strict'
import { BoxGeometry, Mesh, OrthographicCamera, Vector3 } from 'three'
import { applyFrame, project, restoreCamera, snapshot } from '../src/camera.ts'
import { directions, measure } from '../src/framing.ts'
import { modelSlots, select } from '../src/session.ts'

function index(current, parents = [null, 1, 1]) {
  return { current, revisions: parents.map((parent, i) => ({ parent, number: i + 1 })) }
}

test('live selection follows commits and restores, history stays put until resumed', () => {
  const first = select(index(1, [null]))
  assert.deepEqual(first, { a: null, b: 1, follow: true })
  assert.deepEqual(select(index(1, [null]), first, 'compare'), first)
  const live = select(index(3), first)
  assert.equal(live.b, 3)
  assert.equal(select(index(1), live).b, 1)
  const pinned = select(index(3), live, { b: 2 })
  assert.deepEqual(pinned, { a: null, b: 2, follow: false })
  const next = index(4, [null, 1, 1, 3])
  assert.deepEqual(select(next, pinned), pinned)
  assert.deepEqual(select(next, pinned, 'follow'), { a: null, b: 4, follow: true })
})

test('comparison starts at the parent, keeps A across builds, and swaps on restore', () => {
  const split = select(index(3), select(index(3)), 'compare')
  assert.deepEqual(split, { a: 1, b: 3, follow: true })
  const choice = select(index(3), split, { a: 2 })
  assert.deepEqual(choice, { a: 2, b: 3, follow: true })
  const next = select(index(4, [null, 1, 1, 3]), choice)
  assert.deepEqual(next, { a: 2, b: 4, follow: true })
  const restored = select(index(2, [null, 1, 1, 3]), next)
  assert.deepEqual(restored, { a: 4, b: 2, follow: true })
  assert.deepEqual(select(index(2), restored, 'compare'), { a: null, b: 2, follow: true })
  assert.deepEqual(select(index(3), choice, { b: 2 }), { a: 3, b: 2, follow: false })
  const damaged = index(3)
  damaged.revisions[0].unavailable = true
  assert.equal(select(damaged, undefined, 'compare').a, 2)
})

test('late loads cannot overwrite a newer selection, failed pairs preserve the previous model', async () => {
  const disposed = []
  let finish
  const asset = key => ({ key, dispose: () => disposed.push(key) })
  const slots = modelSlots(async key => {
    if (key === 'late') return new Promise(resolve => { finish = () => resolve(asset(key)) })
    if (key === 'bad') throw Error('invalid GLB')
    return asset(key)
  })
  const [original] = await slots(['one'])
  const pending = slots(['one', 'late'])
  const pair = await slots(['one', 'two'])
  finish()
  assert.equal(await pending, undefined)
  assert.equal(pair[0], original)
  assert.deepEqual(disposed, ['late'])
  await assert.rejects(slots(['unused', 'bad']), /invalid GLB/)
  assert.deepEqual(disposed, ['late', 'unused'])
  assert.equal((await slots(['two']))[0], pair[1])
  assert.deepEqual(disposed, ['late', 'unused', 'one'])
})

test('both versions keep their world scale, pan, orientation and zoom through reprojection and reload', () => {
  const small = new Mesh(new BoxGeometry(1, 2, 1))
  const large = new Mesh(new BoxGeometry(4, 3, 1))
  large.position.x = 2
  const eye = directions.front
  const together = measure([small, large], eye)
  assert.equal(together.extent.x, 4.5)
  assert.equal(together.target.x, 1.75)
  const camera = new OrthographicCamera()
  const target = new Vector3()
  const ref = measure(small, eye)
  const frame = { extent: ref.extent, view: 'free' }
  applyFrame(camera, target, ref, new Vector3(1, .5, -1))
  const pan = new Vector3(.3, .1, -.2)
  camera.position.add(pan)
  target.add(pan)
  camera.zoom = 1.6
  const before = snapshot(camera, target, frame)
  project(camera, frame.extent, 900, 600, 60, 50, 80)
  const projection = camera.projectionMatrix.clone()
  project(camera, frame.extent, 450, 600, 60, 50, 80)
  assert.deepEqual(snapshot(camera, target, frame), before)
  const restored = new OrthographicCamera()
  const pivot = new Vector3()
  const saved = restoreCamera(restored, pivot, JSON.stringify(before))
  assert.deepEqual(snapshot(restored, pivot, saved), before)
  project(restored, saved.extent, 900, 600, 60, 50, 80)
  assert.deepEqual(restored.projectionMatrix, projection)
  for (const bad of [null, 'broken', '{}', JSON.stringify({ ...before, zoom: 0 })]) {
    assert.equal(restoreCamera(restored, pivot, bad), undefined)
  }
})
