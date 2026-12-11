const PAPER = '#ece6e2'
const JET = '#353238'
const BODY_TEXT_RATIO = 4.5
const LARGE_TEXT_RATIO = 3
const LARGE_TEXT_PX = 24
const LARGE_BOLD_TEXT_PX = 19
const MIX_STEPS = 20

export const TEAM_COLORS: Record<string, string> = {
  alpine: '#0093cc',
  aston_martin: '#229971',
  audi: '#f50537',
  cadillac: '#909090',
  ferrari: '#e8002d',
  haas: '#b6babd',
  mclaren: '#ff8000',
  mercedes: '#27f4d2',
  rb: '#6692ff',
  red_bull: '#3671c6',
  williams: '#1868db',
}

export function teamColor(constructorId: string | undefined): string {
  if (constructorId === undefined || !Object.hasOwn(TEAM_COLORS, constructorId)) return JET
  return TEAM_COLORS[constructorId]
}

function channels(hex: string): number[] {
  return [1, 3, 5].map((start) => parseInt(hex.slice(start, start + 2), 16))
}

function luminance(hex: string): number {
  const [red, green, blue] = channels(hex).map((value) => {
    const channel = value / 255
    return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * red + 0.7152 * green + 0.0722 * blue
}

export function contrastOnPaper(hex: string): number {
  const [lighter, darker] = [luminance(PAPER), luminance(hex)].sort(
    (first, second) => second - first,
  )
  return (lighter + 0.05) / (darker + 0.05)
}

function mixTowardJet(hex: string, share: number): string {
  const jet = channels(JET)
  const mixed = channels(hex).map((value, index) =>
    Math.round(value + (jet[index] - value) * share)
      .toString(16)
      .padStart(2, '0'),
  )
  return `#${mixed.join('')}`
}

export function readableTeamColor(hex: string, sizePx: number, bold = false): string {
  const isLarge = sizePx >= LARGE_TEXT_PX || (bold && sizePx >= LARGE_BOLD_TEXT_PX)
  const required = isLarge ? LARGE_TEXT_RATIO : BODY_TEXT_RATIO
  for (let step = 0; step < MIX_STEPS; step += 1) {
    const candidate = mixTowardJet(hex, step / MIX_STEPS)
    if (contrastOnPaper(candidate) >= required) return candidate
  }
  return JET
}
