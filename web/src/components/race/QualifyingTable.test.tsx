import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { QualifyingRow } from '../../api/types'
import QualifyingTable from './QualifyingTable'

const ROW: QualifyingRow = {
  position: 2,
  driver: { id: 'one', code: 'ONE', given_name: 'Ada', family_name: 'Alpha' },
  constructor: { id: 'team_one', name: 'Team One' },
  car_number: 7,
  q1: '1:20.100',
  q2: '1:19.500',
  q3: null,
}

describe('QualifyingTable', () => {
  it('shows the position, driver, constructor and the three session times', () => {
    render(<QualifyingTable rows={[ROW]} />)

    const cells = within(screen.getAllByRole('row')[1]).getAllByRole('cell')

    expect(cells.map((cell) => cell.textContent?.trim())).toEqual([
      '2',
      'AAAda AlphaONE',
      'Team One',
      '1:20.100',
      '1:19.500',
      '-',
    ])
  })
})
