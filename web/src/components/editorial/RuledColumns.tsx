import type { CSSProperties, ReactNode } from 'react'

interface RuledColumnsProps {
  children: ReactNode
  template?: string
}

export default function RuledColumns({ children, template = '1fr 1fr' }: RuledColumnsProps) {
  return (
    <div
      style={{ '--columns': template } as CSSProperties}
      className="grid grid-cols-1 divide-y divide-jet/25 md:grid-cols-(--columns) md:divide-x md:divide-y-0 *:min-w-0 *:py-6 md:*:px-7 md:*:first:pl-0 md:*:last:pr-0"
    >
      {children}
    </div>
  )
}
