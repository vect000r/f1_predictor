import { usePrefersReducedMotion } from '../../lib/motion'
import { NumberTicker } from '../magicui/number-ticker'

interface StatProps {
  value: number
  decimals?: number
  prefix?: string
  suffix?: string
  className?: string
}

export default function Stat({ value, decimals = 0, prefix, suffix, className }: StatProps) {
  const reduced = usePrefersReducedMotion()
  const finalText = new Intl.NumberFormat('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value)
  return (
    <span className={className}>
      {prefix}
      {reduced ? (
        finalText
      ) : (
        <NumberTicker value={value} decimalPlaces={decimals} className="text-inherit tracking-normal" />
      )}
      {suffix}
    </span>
  )
}
