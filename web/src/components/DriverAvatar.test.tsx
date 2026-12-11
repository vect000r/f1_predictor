import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import DriverAvatar from './DriverAvatar'

const DRIVER = { given_name: 'given', family_name: 'Family' }

describe('DriverAvatar', () => {
  it('shows upper-case initials and labels the full name', () => {
    render(<DriverAvatar driver={DRIVER} />)

    const avatar = screen.getByRole('img', { name: 'given Family' })

    expect(avatar).toHaveTextContent('GF')
  })

  it('uses palette colours and the given size', () => {
    render(<DriverAvatar driver={DRIVER} size={64} />)

    const avatar = screen.getByRole('img')

    expect(avatar).toHaveClass('border-jet', 'text-jet')
    expect(avatar.style.backgroundColor).toBe('')
    expect(avatar.style.color).toBe('')
    expect(avatar.style.width).toBe('64px')
    expect(avatar.style.height).toBe('64px')
  })
})
