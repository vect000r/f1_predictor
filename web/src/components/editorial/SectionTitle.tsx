import type { ReactNode } from 'react'

interface SectionTitleProps {
  children: ReactNode
  id?: string
}

export default function SectionTitle({ children, id }: SectionTitleProps) {
  return (
    <h2 id={id} className="mb-3 font-display text-[22px] font-bold">
      {children}
    </h2>
  )
}
