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
  'py-2 first:col-span-2 first:border-b first:border-silver md:first:col-span-1 md:first:border-b-0 [&:nth-child(2)]:pr-4 [&:nth-child(3)]:border-l [&:nth-child(3)]:border-silver [&:nth-child(3)]:pl-4 md:px-6 md:first:pl-0 md:last:pr-0 md:[&:not(:first-child)]:border-l md:border-silver'
const LABEL_CLASS = 'mb-1 text-[11px] font-semibold uppercase tracking-[0.14em]'
const ROW_CLASS = 'border-b border-dotted border-silver py-1 text-sm last:border-b-0'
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
    <footer className="mt-4 border-t-[3px] border-double border-jet pt-4">
      <div className="flex flex-col gap-1 pb-3 md:flex-row md:items-baseline md:justify-between md:gap-8">
        <Link
          to="/"
          className="font-display text-[30px] leading-none font-black tracking-[-0.02em]"
        >
          {SITE_NAME_PARTS.lead} <i className="text-pennred">{SITE_NAME_PARTS.accent}</i>
        </Link>
        <p className="font-display text-sm italic md:text-base">
          Forecasts for every grand prix, built on open data.
        </p>
      </div>
      <div className="grid grid-cols-2 border-t border-jet md:grid-cols-3">
        <Column label="Pages">
          <nav aria-label="Footer">
            <ul className="grid grid-cols-3 gap-x-4 md:grid-cols-2 md:gap-x-6">
              {NAV_LINKS.map(({ to, label }) => (
                <li
                  key={to}
                  className={`${ROW_CLASS} [&:nth-last-child(-n+3)]:border-b-0 md:[&:nth-last-child(-n+3)]:border-b md:[&:nth-last-child(-n+2)]:border-b-0`}
                >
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
              <ExternalLink href="https://creativecommons.org/licenses/by-nc-sa/4.0/">
                CC BY-NC-SA 4.0
              </ExternalLink>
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
            <li className={ROW_CLASS}>
              <Link to="/about" className={LINK_CLASS}>
                About this site
              </Link>
            </li>
          </ul>
        </Column>
      </div>
      <p className="mt-4 mb-8 bg-jet px-4 py-2 text-[11px] leading-snug text-paper">{DISCLAIMER}</p>
    </footer>
  )
}
