import { describe, expect, it } from 'vitest'
import { contrastOnPaper, readableTeamColor, TEAM_COLORS, teamColor } from './teamColors'

const JET = '#353238'

describe('teamColor', () => {
  it('returns the mapped colour', () => {
    expect(teamColor('ferrari')).toBe(TEAM_COLORS.ferrari)
  })

  it.each([undefined, 'unknown_team', 'toString'])('falls back to jet for %s', (id) => {
    expect(teamColor(id)).toBe(JET)
  })
})

describe('readableTeamColor', () => {
  it('darkens a light colour', () => {
    const result = readableTeamColor('#27f4d2', 14)

    expect(result).not.toBe('#27f4d2')
    expect(contrastOnPaper(result)).toBeGreaterThanOrEqual(4.5)
  })

  it('leaves jet unchanged', () => {
    expect(readableTeamColor(JET, 14)).toBe(JET)
  })

  it('asks less contrast of large and of large bold text', () => {
    const small = contrastOnPaper(readableTeamColor('#ff8000', 19))

    expect(contrastOnPaper(readableTeamColor('#ff8000', 24))).toBeLessThan(small)
    expect(contrastOnPaper(readableTeamColor('#ff8000', 19, true))).toBeLessThan(small)
  })

  it.each(Object.entries(TEAM_COLORS))('keeps %s readable at 14px and 48px', (_, color) => {
    expect(contrastOnPaper(readableTeamColor(color, 14))).toBeGreaterThanOrEqual(4.5)
    expect(contrastOnPaper(readableTeamColor(color, 48))).toBeGreaterThanOrEqual(3)
  })
})
