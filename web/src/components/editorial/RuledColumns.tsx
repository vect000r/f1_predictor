import type { CSSProperties, ReactNode } from 'react'

type Breakpoint = 'md' | 'lg'

interface RuledColumnsProps {
  children: ReactNode
  template?: string
  flush?: boolean
  from?: Breakpoint
}

const SPLIT_CLASS: Record<Breakpoint, string> = {
  md: 'md:grid-cols-(--columns) md:divide-x md:divide-y-0 md:*:px-7 md:*:first:pl-0 md:*:last:pr-0',
  lg: 'lg:grid-cols-(--columns) lg:divide-x lg:divide-y-0 lg:*:px-7 lg:*:first:pl-0 lg:*:last:pr-0',
}

const FLUSH_CLASS: Record<Breakpoint, string> = {
  md: '*:py-6 *:first:pt-0 *:last:pb-0 md:*:py-0',
  lg: '*:py-6 *:first:pt-0 *:last:pb-0 lg:*:py-0',
}

export default function RuledColumns({
  children,
  template = '1fr 1fr',
  flush = false,
  from = 'md',
}: RuledColumnsProps) {
  return (
    <div
      style={{ '--columns': template } as CSSProperties}
      className={`grid grid-cols-1 divide-y divide-jet/25 *:min-w-0 ${SPLIT_CLASS[from]} ${flush ? FLUSH_CLASS[from] : '*:py-6'}`}
    >
      {children}
    </div>
  )
}
