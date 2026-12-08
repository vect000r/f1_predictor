const DIGITS = /^\d+$/

export function isPositiveSafeInt(value: number): boolean {
  return Number.isSafeInteger(value) && value > 0
}

export function parsePositiveIntParam(value: string | null | undefined): number | null {
  if (value === null || value === undefined || !DIGITS.test(value)) return null
  const parsed = Number(value)
  return isPositiveSafeInt(parsed) ? parsed : null
}
