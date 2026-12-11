import { describe, expect, it } from 'vitest'
import styles from '../index.css?raw'

const BODY_TEXT_RATIO = 4.5
const LARGE_TEXT_RATIO = 3

function token(name: string): string {
  const match = styles.match(new RegExp(`--color-${name}: (#[0-9a-f]{6})`))
  if (!match) throw new Error(`Missing colour token ${name}`)
  return match[1]
}

function luminance(hex: string): number {
  const [red, green, blue] = [1, 3, 5].map((start) => {
    const channel = parseInt(hex.slice(start, start + 2), 16) / 255
    return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue
}

function ratio(text: string, background: string): number {
  const [lighter, darker] = [luminance(token(text)), luminance(token(background))].sort(
    (first, second) => second - first,
  )
  return (lighter + 0.05) / (darker + 0.05)
}

describe('colour contrast', () => {
  it.each([
    ['jet', 'paper'],
    ['pennred', 'paper'],
    ['paper', 'jet'],
    ['silver', 'jet'],
    ['jet', 'silver'],
  ])('keeps small %s text readable on %s', (text, background) => {
    expect(ratio(text, background)).toBeGreaterThanOrEqual(BODY_TEXT_RATIO)
  })

  it('keeps jasper headline emphasis readable as large text on paper', () => {
    expect(ratio('jasper', 'paper')).toBeGreaterThanOrEqual(LARGE_TEXT_RATIO)
  })
})
