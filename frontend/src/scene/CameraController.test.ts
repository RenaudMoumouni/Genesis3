import { describe, expect, it } from 'vitest'
import { cameraViewFor } from './CameraController'

describe('camera validation views', () => {
  it('targets each canonical water region and a whole-world panorama', () => {
    expect(cameraViewFor('lake').target).toEqual([-48, 0.5, -43])
    expect(cameraViewFor('pond').target).toEqual([79, 0.5, 73])
    expect(cameraViewFor('pond').position).toEqual([60, 22, 85])
    expect(cameraViewFor('legacy').target).toEqual([-86, -1, -86])
    expect(cameraViewFor('panorama').target).toEqual([-20, 0, -10])
    expect(cameraViewFor('waters').position[1]).toBeGreaterThan(100)
    expect(cameraViewFor('unknown')).toEqual(cameraViewFor('trees'))
  })
})
