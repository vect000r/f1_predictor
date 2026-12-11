import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { AUTHOR_LINKS, DISCLAIMER, SITE_NAME_PARTS } from '../../lib/site'

const NAV_LINKS = [
  { to: '/', label: 'Overview' },
  { to: '/schedule', label: 'Schedule' },
  { to: '/standings', label: 'Standings' },
  { to: '/drivers', label: 'Drivers' },
  { to: '/predictions', label: 'Predictions' },
  { to: '/about', label: 'About' },
]

const COLUMN_CLASS =
  'py-6 md:px-6 lg:px-8 md:first:pl-0 md:last:pr-0 md:[&:not(:first-child)]:border-l md:border-silver'
const LABEL_CLASS = 'mb-3 text-[11px] font-semibold uppercase tracking-[0.14em]'
const ROW_CLASS = 'border-b border-dotted border-silver py-2 text-[15px] last:border-b-0'
const LINK_CLASS = 'underline decoration-1 underline-offset-4 hover:text-pennred'

function ExternalLink({ href, children }: { href: string; children: string }) {
  return (
    <a href={href} rel="noreferrer" target="_blank" className={LINK_CLASS}>
      {children}
    </a>
  )
}

function Column({ label, children }: { label: string; children: ReactNode }) {
  return (
    <section className={COLUMN_CLASS}>
      <h2 className={LABEL_CLASS}>{label}</h2>
      {children}
    </section>
  )
}

export default function Footer() {
  const authorLinks = [
    { label: 'GitHub', href: AUTHOR_LINKS.github },
    { label: 'LinkedIn', href: AUTHOR_LINKS.linkedin },
  ].filter(({ href }) => href !== '')
  return (
    <footer className="mt-6 border-t-[3px] border-double border-jet pt-8 md:pt-10">
      <div className="flex flex-col gap-3 pb-8 lg:flex-row lg:items-end lg:justify-between lg:gap-10">
        <Link
          to="/"
          className="font-display text-[48px] leading-none font-black tracking-[-0.02em] md:text-[64px] lg:text-[72px]"
        >
          {SITE_NAME_PARTS.lead} <i className="text-pennred">{SITE_NAME_PARTS.accent}</i>
        </Link>
        <p className="max-w-[34ch] font-display text-lg italic lg:text-right">
          Forecasts for every grand prix, built on open data.
        </p>
      </div>
      <div className="grid border-t border-jet md:grid-cols-3">
        <Column label="Pages">
          <nav aria-label="Footer">
            <ul>
              {NAV_LINKS.map(({ to, label }) => (
                <li key={to} className={ROW_CLASS}>
                  <Link to={to} className="hover:text-pennred">
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </Column>
        <Column label="Data">
          <ul>
            <li className={ROW_CLASS}>
              <ExternalLink href="https://github.com/jolpica/jolpica-f1">Jolpica-F1</ExternalLink>
            </li>
            <li className={ROW_CLASS}>
              <ExternalLink href="https://openf1.org">OpenF1</ExternalLink>
            </li>
            <li className={ROW_CLASS}>
              Licence{' '}
              <ExternalLink href="https://creativecommons.org/licenses/by-nc-sa/4.0/">
                CC BY-NC-SA 4.0
              </ExternalLink>
            </li>
            <li className={ROW_CLASS}>
              <Link to="/about" className={LINK_CLASS}>
                About this site
              </Link>
            </li>
          </ul>
        </Column>
        <Column label="Author">
          <ul aria-label="Author">
            {authorLinks.map(({ label, href }) => (
              <li key={label} className={ROW_CLASS}>
                <ExternalLink href={href}>{label}</ExternalLink>
              </li>
            ))}
          </ul>
        </Column>
      </div>
      <p className="mb-10 bg-jet px-4 py-4 text-xs leading-relaxed text-paper md:px-6">
        {DISCLAIMER}
      </p>
    </footer>
  )
}
