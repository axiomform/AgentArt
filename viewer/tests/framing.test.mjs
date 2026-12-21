import { test } from 'node:test'
import assert from 'node:assert/strict'
import { BoxGeometry, Group, Matrix4, Mesh, Vector3 } from 'three'
import { dimensionsLabel, directions, measure, unitsPerPixel } from '../src/framing.ts'

test('the exported front and plan agree with the recipe axes', () => {
  assert.deepEqual(directions.front.toArray(), [0, 0, -1])
  assert.deepEqual(directions.side.toArray(), [1, 0, 0])
  assert.deepEqual(directions.back.toArray(), [0, 0, 1])
  const rotation = new Matrix4().lookAt(directions.top, new Vector3(), new Vector3(0, 1, 0))
  const forward = new Vector3(0, 0, -1).transformDirection(rotation.transpose())
  assert.ok(forward.y > 0.99999)
})

test('framing includes transformed meshes and excludes invisible helpers', () => {
  const root = new Group()
  const box = new Mesh(new BoxGeometry(2, 3, 4))
  const helper = new Mesh(new BoxGeometry(60, 60, 60))
  helper.visible = false
  root.position.set(100, -1, 2)
  box.position.set(2, 3, 4)
  root.add(box, helper)
  for (const eye of Object.values(directions)) {
    const { target, triangles } = measure(root, eye)
    assert.equal(triangles, 12)
    assert.ok(target.distanceTo(new Vector3(102, 2, 6)) < 1e-9)
  }
  assert.deepEqual(measure(root, directions.front).extent.toArray(), [2, 3, 4])
  assert.deepEqual(measure(root, directions.side).extent.toArray(), [4, 3, 2])
  assert.throws(() => measure(new Group(), directions.free))
})

test('allow breathing room on both axes at phone and desktop sizes', () => {
  for (const [width, height] of [[220, 600], [1150, 480]]) {
    for (const scale of [.001, 1, 180]) {
      const size = new Vector3(1, 2, 3).multiplyScalar(scale)
      const unit = unitsPerPixel(size, width, height)
      assert.ok(size.x / unit < width && size.y / unit < height)
      assert.ok(Math.max(size.x / (unit * width), size.y / (unit * height)) > .85)
    }
    assert.ok(unitsPerPixel(new Vector3(0, 0, 10), width, height) > 0)
  }
})

test('show consistent recipe units at different scales', () => {
  assert.equal(dimensionsLabel([.001, .031, .01]), '1 × 31 × 10 mm')
  assert.equal(dimensionsLabel([.34400001, .638238, .32]), '34.4 × 63.82 × 32 cm')
  assert.equal(dimensionsLabel([.5, 10, 3.125]), '0.5 × 10 × 3.125 m')
})
