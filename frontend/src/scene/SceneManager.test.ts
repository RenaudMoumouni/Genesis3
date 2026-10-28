import { describe, expect, it, vi } from 'vitest'
import { observeElementSize } from './SceneManager'

describe('viewport resize observation', () => {
  it('observes the canvas container and disconnects cleanly', () => {
    const observe = vi.fn()
    const disconnect = vi.fn()
    const Observer = class {
      observe = observe
      disconnect = disconnect
    }
    const element = {} as Element
    const stop = observeElementSize(element, vi.fn(), Observer)

    expect(observe).toHaveBeenCalledWith(element)
    stop()
    expect(disconnect).toHaveBeenCalledOnce()
  })
})
