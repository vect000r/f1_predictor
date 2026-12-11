import type { ReactNode } from 'react'

interface BigNumeralProps {
  children: ReactNode
  prefix?: string
  color?: string
}

export default function BigNumeral({ children, prefix, color }: BigNumeralProps) {
  return (
    <p
      style={{ color }}
      className="font-display text-[140px] font-black leading-[0.8] tracking-[-0.06em] text-pennred md:text-[220px]"
    >
      {prefix && <small className="align-top text-[40px] text-jet md:text-[60px]">{prefix}</small>}
      {children}
    </p>
  )
}
