import { describe, expect, it } from 'vitest'
import { DISCLAIMER } from './site'

describe('DISCLAIMER', () => {
  it('is the exact legal wording', () => {
    expect(DISCLAIMER).toBe(
      'This is an unofficial project and is not associated in any way with the Formula 1 companies. ' +
        'F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP, GRAND PRIX and related marks ' +
        'are trade marks of Formula One Licensing B.V.',
    )
  })
})
