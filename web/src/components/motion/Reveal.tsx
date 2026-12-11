import type { ReactNode } from 'react'
import { usePrefersReducedMotion } from '../../lib/motion'
import { BlurFade } from '../magicui/blur-fade'

interface RevealProps {
  children: ReactNode
  delay?: number
  className?: string
}

export default function Reveal({ children, delay = 0, className }: RevealProps) {
  if (usePrefersReducedMotion()) return <div className={className}>{children}</div>
  return (
    <BlurFade inView delay={delay} className={className}>
      {children}
    </BlurFade>
  )
}
