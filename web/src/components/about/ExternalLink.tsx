import type { ReactNode } from 'react'

export default function ExternalLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a href={href} rel="noreferrer" className="underline hover:text-pennred">
      {children}
    </a>
  )
}
