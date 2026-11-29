export interface FormatOptions {
  locale?: string
  timeZone?: string
}

const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/
const DIGITS = /^\d+$/
const POSITION_LABELS = new Map([
  ['R', 'DNF'],
  ['D', 'DSQ'],
  ['W', 'DNS'],
  ['N', 'NC'],
  ['E', 'EXC'],
  ['F', 'DNQ'],
])
const NO_POSITION = '-'
const SECOND_MS = 1000
const MINUTE_MS = 60 * SECOND_MS
const HOUR_MS = 60 * MINUTE_MS
const DAY_MS = 24 * HOUR_MS
const RELATIVE_UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ['year', 365 * DAY_MS],
  ['month', 30 * DAY_MS],
  ['week', 7 * DAY_MS],
  ['day', DAY_MS],
  ['hour', HOUR_MS],
  ['minute', MINUTE_MS],
]

export function formatDateTime(iso: string, { locale, timeZone }: FormatOptions = {}): string {
  return new Intl.DateTimeFormat(locale, {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone,
  }).format(new Date(iso))
}

export function formatDate(iso: string, { locale, timeZone }: FormatOptions = {}): string {
  return new Intl.DateTimeFormat(locale, {
    dateStyle: 'medium',
    timeZone: DATE_ONLY.test(iso) ? 'UTC' : timeZone,
  }).format(new Date(iso))
}

export function formatRelative(iso: string, now: Date, locale?: string): string {
  const difference = new Date(iso).getTime() - now.getTime()
  const [unit, size] = RELATIVE_UNITS.find(([, ms]) => Math.abs(difference) >= ms) ?? [
    'second',
    SECOND_MS,
  ]
  return new Intl.RelativeTimeFormat(locale, { numeric: 'auto' }).format(
    Math.trunc(difference / size),
    unit,
  )
}

export function formatPoints(points: number): string {
  return String(Number(points.toFixed(1)))
}

export function formatPosition(position: number | null, positionText: string | null): string {
  if (positionText === null) return position === null ? NO_POSITION : `P${position}`
  if (DIGITS.test(positionText)) return position === null ? positionText : `P${position}`
  return POSITION_LABELS.get(positionText) ?? positionText
}
