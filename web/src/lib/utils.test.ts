import { describe, expect, it } from 'vitest'
import { cn } from './utils'

describe('cn', () => {
  it('joins truthy classes and lets the later Tailwind class win', () => {
    expect(cn('p-2', false, 'text-jet', 'p-4')).toBe('text-jet p-4')
  })
})
