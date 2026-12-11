import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { PRACTICE_TWO } from '../../test/pace'
import PaceChart from './PaceChart'

describe('PaceChart', () => {
  it('lists drivers fastest first with the gap in seconds', () => {
    render(<PaceChart drivers={PRACTICE_TWO.drivers} label="Practice 2 long-run pace" />)

    const table = screen.getByRole('table', { name: 'Practice 2 long-run pace' })
    const rows = within(table).getAllByRole('row').slice(1)

    expect(rows.map((row) => row.textContent)).toEqual([
      'FASRed TeamFastest',
      'MiddleUnknown+0.400',
      'SLORed Team+0.800',
    ])
  })

  it('draws the fastest bar in pennred and the others in jet', () => {
    const { container } = render(<PaceChart drivers={PRACTICE_TWO.drivers} label="Pace" />)

    const bars = [...container.querySelectorAll('[data-bar="pace"]')]

    expect(bars.map((bar) => bar.className.includes('bg-pennred'))).toEqual([true, false, false])
    expect(bars.map((bar) => (bar as HTMLElement).style.width)).toEqual(['2%', '50%', '100%'])
  })

  it('hides the decorative bars from assistive technology', () => {
    const { container } = render(<PaceChart drivers={PRACTICE_TWO.drivers} label="Pace" />)

    for (const bar of container.querySelectorAll('[data-bar="pace"]')) {
      expect(bar.closest('[aria-hidden="true"]')).not.toBeNull()
    }
  })

  it('names the driver in full for the code abbreviation', () => {
    render(<PaceChart drivers={PRACTICE_TWO.drivers} label="Pace" />)

    expect(screen.getByText('FAS')).toHaveAttribute('title', 'Fay Fast')
  })
})
