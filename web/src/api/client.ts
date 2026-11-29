export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function pathOnly(path: string): string {
  return path.split('?')[0]
}

function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, { headers: { Accept: 'application/json' }, signal })
  } catch (error) {
    if (isAbort(error)) throw error
    throw new ApiError(`Network error requesting ${pathOnly(path)}`, 0)
  }
  if (!response.ok) {
    throw new ApiError(
      `Request to ${pathOnly(path)} failed with status ${response.status}`,
      response.status,
    )
  }
  try {
    return (await response.json()) as T
  } catch (error) {
    if (isAbort(error)) throw error
    throw new ApiError(`Invalid JSON from ${pathOnly(path)}`, response.status)
  }
}
