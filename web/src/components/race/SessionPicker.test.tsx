import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import SessionPicker from './SessionPicker'

describe('SessionPicker', () => {
  it('marks the current session and reports a change', async () => {
    const onChange = vi.fn()
    render(<SessionPicker types={['practice_1', 'practice_2']} value="practice_2" onChange={onChange} />)

    expect(screen.getByRole('button', { name: 'Practice 2' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Practice 1' })).toHaveAttribute('aria-pressed', 'false')

    await userEvent.click(screen.getByRole('button', { name: 'Practice 1' }))

    expect(onChange).toHaveBeenCalledWith('practice_1')
  })
})
