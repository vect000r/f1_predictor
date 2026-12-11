import { describe, expect, it } from 'vitest'
import styles from '../index.css?raw'

describe('fonts', () => {
  it('uses Source Serif 4 as the body face with lining tabular figures', () => {
    expect(styles).toContain('--font-sans: "Source Serif 4 Variable", serif;')
    expect(styles).toContain('font-variant-numeric: tabular-nums lining-nums;')
    expect(styles).not.toMatch(/Inter Variable|sans-serif/)
  })
})
