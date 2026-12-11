import type { ReactNode } from 'react'

export default function Kicker({ children }: { children: ReactNode }) {
  return (
    <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-pennred">{children}</p>
  )
}
