import type { ReactNode } from 'react'
import SectionTitle from '../editorial/SectionTitle'
import Reveal from '../motion/Reveal'

interface AboutSectionProps {
  title: string
  delay?: number
  children: ReactNode
}

export default function AboutSection({ title, delay = 0, children }: AboutSectionProps) {
  return (
    <Reveal delay={delay}>
      <section className="max-w-[70ch] space-y-3 border-t border-jet pt-5">
        <SectionTitle>{title}</SectionTitle>
        {children}
      </section>
    </Reveal>
  )
}
