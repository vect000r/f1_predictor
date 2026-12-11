import { describe, expect, it } from 'vitest'
import { chartLineStyle, colorForHue, constructorColor, fnv1a } from './colors'

function luminanceOf(background: string): number {
  const [hue, saturation, lightness] = background.match(/[\d.]+/g)!.map(Number)
  const s = saturation / 100
  const l = lightness / 100
  const a = s * Math.min(l, 1 - l)
  const channels = [0, 8, 4].map((n) => {
    const k = (n + hue / 30) % 12
    const value = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1))
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]
}

function contrast(first: number, second: number): number {
  return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05)
}

const FOREGROUND_LUMINANCE: Record<string, number> = { '#fff': 1, '#000': 0 }
const MINIMUM_CONTRAST = 4.5
const SAMPLE_IDS = Array.from({ length: 120 }, (_, index) => `team_${index}`)

describe('fnv1a', () => {
  it.each([
    ['', 0x811c9dc5],
    ['a', 0xe40c292c],
    ['foobar', 0xbf9cf968],
  ])('hashes %j to the published 32-bit value', (text, expected) => {
    expect(fnv1a(text)).toBe(expected)
  })
})

describe('constructorColor', () => {
  it('is deterministic and uses an hsl background with a hue below 360', () => {
    const first = constructorColor('red_bull')

    expect(constructorColor('red_bull')).toEqual(first)
    expect(first.background).toBe(`hsl(${fnv1a('red_bull') % 360} 65% 42%)`)
  })

  it('gives different ids different colours most of the time', () => {
    const backgrounds = new Set(SAMPLE_IDS.map((id) => constructorColor(id).background))

    expect(backgrounds.size).toBeGreaterThan(SAMPLE_IDS.length / 2)
  })

  it.each([null, undefined, ''])('gives %j a neutral grey', (id) => {
    expect(constructorColor(id)).toEqual({ background: 'hsl(0 0% 45%)', foreground: '#fff' })
  })

  it('reaches WCAG AA contrast for every hue and for the neutral grey', () => {
    const colors = Array.from({ length: 360 }, (_, hue) => colorForHue(hue))

    for (const { background, foreground } of [...colors, constructorColor(null)]) {
      const luminance = luminanceOf(background)
      const chosen = contrast(luminance, FOREGROUND_LUMINANCE[foreground])
      const other = contrast(luminance, 1 - FOREGROUND_LUMINANCE[foreground])
      expect(chosen, background).toBeGreaterThanOrEqual(MINIMUM_CONTRAST)
      expect(chosen, background).toBeGreaterThanOrEqual(other)
    }
    expect(new Set(colors.map((color) => color.foreground))).toEqual(new Set(['#fff', '#000']))
  })

  it('builds constructor colours from the hue helper', () => {
    expect(constructorColor('red_bull')).toEqual(colorForHue(fnv1a('red_bull') % 360))
  })
})

describe('chartLineStyle', () => {
  it('gives the four leading lines their own style and the rest thin silver', () => {
    expect([0, 1, 2, 3].map((rank) => chartLineStyle(rank).color)).toEqual([
      'var(--color-pennred)',
      'var(--color-jet)',
      'var(--color-jasper)',
      'var(--color-jet)',
    ])
    expect(chartLineStyle(3).dashArray).toBe('6 4')
    expect(chartLineStyle(4)).toEqual({
      color: 'var(--color-silver)',
      width: 1,
      dashArray: undefined,
    })
  })
})
