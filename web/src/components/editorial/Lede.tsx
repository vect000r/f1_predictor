import type { ReactNode } from 'react'

export default function Lede({ children }: { children: ReactNode }) {
  return <p className="max-w-[34ch] font-display text-[21px] leading-[1.45]">{children}</p>
}
