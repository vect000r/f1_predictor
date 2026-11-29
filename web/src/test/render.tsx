import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import { vi } from 'vitest'

interface StubResponse {
  status: number
  body: unknown
}

interface RenderOptions {
  route?: string
  responses?: Record<string, unknown>
}

function isStubResponse(value: unknown): value is StubResponse {
  return typeof value === 'object' && value !== null && 'status' in value && 'body' in value
}

function stubFetch(responses: Record<string, unknown>) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (path: string) => {
      const entry = responses[path]
      if (entry === undefined) return Response.json({ detail: 'Not Found' }, { status: 404 })
      if (isStubResponse(entry)) return Response.json(entry.body, { status: entry.status })
      return Response.json(entry)
    }),
  )
}

export function renderWithProviders(
  ui: ReactElement,
  { route = '/', responses = {} }: RenderOptions = {},
) {
  stubFetch(responses)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[route]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  )
}
