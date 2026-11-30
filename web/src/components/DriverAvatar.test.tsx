import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { constructorColor } from '../lib/colors'
import DriverAvatar from './DriverAvatar'

function normalized(property: 'backgroundColor' | 'color', value: string): string {
  const probe = document.createElement('div')
  probe.style[property] = value
  return probe.style[property]
}

const DRIVER = { given_name: 'given', family_name: 'Family' }

describe('DriverAvatar', () => {
  it('shows upper-case initials and labels the full name', () => {
    render(<DriverAvatar driver={DRIVER} constructor={{ id: 'team_one' }} />)

    const avatar = screen.getByRole('img', { name: 'given Family' })

    expect(avatar).toHaveTextContent('GF')
  })

  it('uses the constructor colour and the size', () => {
    const { background, foreground } = constructorColor('team_one')
    render(<DriverAvatar driver={DRIVER} constructor={{ id: 'team_one' }} size={64} />)

    const style = screen.getByRole('img').style

    expect(style.backgroundColor).toBe(normalized('backgroundColor', background))
    expect(style.color).toBe(normalized('color', foreground))
    expect(style.width).toBe('64px')
    expect(style.height).toBe('64px')
  })

  it('uses the neutral colour without a constructor', () => {
    render(<DriverAvatar driver={DRIVER} constructor={null} />)

    const expected = normalized('backgroundColor', constructorColor(null).background)

    expect(screen.getByRole('img').style.backgroundColor).toBe(expected)
  })
})
