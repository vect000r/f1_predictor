import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { MODEL } from '../../test/predictions'
import ModelNote from './ModelNote'

describe('ModelNote', () => {
  it('names the data cutoff without claiming a simulation count', () => {
    render(<ModelNote model={MODEL} inSample={false} />)

    const note = screen.getByRole('complementary', { name: 'The model' })
    expect(note).toHaveTextContent('results up to round 3 of 2031')
    expect(note).toHaveTextContent('thousands of simulated races')
    expect(note).not.toHaveTextContent('flatters')
  })

  it('warns when the model already saw the race', () => {
    render(<ModelNote model={MODEL} inSample />)

    expect(screen.getByText(/this comparison flatters it/)).toBeVisible()
  })
})
