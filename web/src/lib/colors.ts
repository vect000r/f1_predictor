export interface ChartLineStyle {
  color: string
  width: number
  dashArray: string | undefined
}

const LEADING_LINE_STYLES: ChartLineStyle[] = [
  { color: 'var(--color-pennred)', width: 2.5, dashArray: undefined },
  { color: 'var(--color-jet)', width: 2.5, dashArray: undefined },
  { color: 'var(--color-jasper)', width: 2.5, dashArray: undefined },
  { color: 'var(--color-jet)', width: 2, dashArray: '6 4' },
]
const TRAILING_LINE_STYLE: ChartLineStyle = {
  color: 'var(--color-silver)',
  width: 1,
  dashArray: undefined,
}

export function chartLineStyle(rank: number): ChartLineStyle {
  return LEADING_LINE_STYLES[rank] ?? TRAILING_LINE_STYLE
}
