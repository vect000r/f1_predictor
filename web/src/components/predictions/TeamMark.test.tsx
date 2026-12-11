import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { teamColor } from '../../lib/teamColors'
import TeamMark from './TeamMark'

describe('TeamMark', () => {
  it('paints a hidden swatch in the team colour', () => {
    const { container } = render(<TeamMark constructorId="ferrari" />)
    const mark = container.querySelector<HTMLElement>('[data-team-mark="ferrari"]')
    expect(mark).toHaveAttribute('aria-hidden', 'true')
    expect(mark?.style.backgroundColor).not.toBe('')
    expect(teamColor('ferrari')).toBe('#e8002d')
  })

  it('falls back to jet for an unknown team', () => {
    const { container } = render(<TeamMark constructorId={undefined} />)
    expect(container.querySelector<HTMLElement>('[data-team-mark]')?.style.backgroundColor).toBe(
      'rgb(53, 50, 56)',
    )
  })
})
