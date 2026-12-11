import type { ReactNode } from 'react'
import { usePrefersReducedMotion } from '../../lib/motion'
import { Marquee } from '../magicui/marquee'

interface TickerProps {
  children: ReactNode
}

const ROW_CLASS = 'flex flex-wrap justify-center gap-x-14 gap-y-1 px-9 py-2'

export default function Ticker({ children }: TickerProps) {
  if (usePrefersReducedMotion()) return <div className={ROW_CLASS}>{children}</div>
  return (
    <>
      <div className="sr-only">{children}</div>
      <div aria-hidden="true">
        <Marquee pauseOnHover repeat={3} className="whitespace-nowrap py-2 [--gap:3.5rem]">
          {children}
        </Marquee>
      </div>
    </>
  )
}
