import type { ReactNode } from 'react'

export default function PullQuote({ children }: { children: ReactNode }) {
  return (
    <blockquote className="border-t-4 border-pennred pt-3.5 font-display text-[26px] italic leading-[1.3] [&_b]:font-black [&_b]:not-italic [&_b]:text-pennred">
      {children}
    </blockquote>
  )
}
