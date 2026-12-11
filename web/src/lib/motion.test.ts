import { act, renderHook } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { stubReducedMotion } from '../test/motion'
import { usePrefersReducedMotion } from './motion'

describe('usePrefersReducedMotion', () => {
  it('follows the media query and updates when it changes', () => {
    const media = stubReducedMotion(false)
    const { result } = renderHook(() => usePrefersReducedMotion())
    expect(result.current).toBe(false)

    act(() => media.change(true))

    expect(result.current).toBe(true)
  })

  it('assumes reduced motion when media queries are unavailable', () => {
    const { result } = renderHook(() => usePrefersReducedMotion())

    expect(result.current).toBe(true)
  })
})
