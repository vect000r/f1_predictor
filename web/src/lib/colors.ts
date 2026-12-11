export interface ConstructorColor {
  background: string
  foreground: string
}

const FNV_OFFSET_BASIS = 0x811c9dc5
const FNV_PRIME = 0x01000193
const HUE_COUNT = 360
const SATURATION = 65
const LIGHTNESS = 42
const WHITE_FOREGROUND = '#fff'
const DARK_FOREGROUND = '#000'
const NEUTRAL_COLOR: ConstructorColor = {
  background: 'hsl(0 0% 45%)',
  foreground: WHITE_FOREGROUND,
}

export function fnv1a(text: string): number {
  let hash = FNV_OFFSET_BASIS
  for (let index = 0; index < text.length; index += 1) {
    hash ^= text.charCodeAt(index)
    hash = Math.imul(hash, FNV_PRIME) >>> 0
  }
  return hash
}

function channel(hue: number, offset: number): number {
  const saturation = SATURATION / 100
  const lightness = LIGHTNESS / 100
  const amount = saturation * Math.min(lightness, 1 - lightness)
  const position = (offset + hue / 30) % 12
  return lightness - amount * Math.max(-1, Math.min(position - 3, 9 - position, 1))
}

function linearize(value: number): number {
  return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4
}

function relativeLuminance(hue: number): number {
  const [red, green, blue] = [0, 8, 4].map((offset) => linearize(channel(hue, offset)))
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue
}

function foregroundFor(hue: number): string {
  const luminance = relativeLuminance(hue)
  const whiteContrast = 1.05 / (luminance + 0.05)
  const darkContrast = (luminance + 0.05) / 0.05
  return whiteContrast >= darkContrast ? WHITE_FOREGROUND : DARK_FOREGROUND
}

export function colorForHue(hue: number): ConstructorColor {
  return {
    background: `hsl(${hue} ${SATURATION}% ${LIGHTNESS}%)`,
    foreground: foregroundFor(hue),
  }
}

export function constructorColor(id: string | null | undefined): ConstructorColor {
  return id ? colorForHue(fnv1a(id) % HUE_COUNT) : NEUTRAL_COLOR
}

export interface ChartLineStyle {
  color: string
  width: number
  dashArray: string | undefined
}

const LEADING_LINE_STYLES: ChartLineStyle[] = [
  { color: 'var(--color-pennred)', width: 2.5, dashArray: undefined },
  { color: 'var(--color-jet)', width: 2.5, dashArray: undefined },
  { color: 'var(--color-jasper)', width: 2.5, dashArray: undefined },
  { color: 'var(--color-jet)', width: 2, dashArray: '6 4' },
]
const TRAILING_LINE_STYLE: ChartLineStyle = {
  color: 'var(--color-silver)',
  width: 1,
  dashArray: undefined,
}

export function chartLineStyle(rank: number): ChartLineStyle {
  return LEADING_LINE_STYLES[rank] ?? TRAILING_LINE_STYLE
}
