import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import MethodDiagram from './MethodDiagram'

describe('MethodDiagram', () => {
  it('walks from the data to the site in five steps', () => {
    render(<MethodDiagram />)

    const list = screen.getByRole('list', { name: 'From results to predictions' })

    expect(
      within(list)
        .getAllByRole('heading', { level: 3 })
        .map((heading) => heading.textContent),
    ).toEqual(['Data', 'Sync', 'Database', 'Predictions', 'This site'])
  })
})
