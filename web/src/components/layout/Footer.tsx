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

const LINK_CLASS = 'underline decoration-1 underline-offset-4 hover:text-pennred'

function ExternalLink({ href, children }: { href: string; children: string }) {
  return (
    <a href={href} rel="noreferrer" target="_blank" className={LINK_CLASS}>
      {children}
    </a>
  )
}

export default function Footer() {
  const authorLinks = [
    { label: 'GitHub', href: AUTHOR_LINKS.github },
    { label: 'LinkedIn', href: AUTHOR_LINKS.linkedin },
  ].filter(({ href }) => href !== '')
  return (
    <footer className="mt-4 border-t-[3px] border-double border-jet pt-4">
      <div className="flex flex-col gap-3 pb-3 md:flex-row md:items-baseline md:justify-between md:gap-8">
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <Link
            to="/"
            className="font-display text-[26px] leading-none font-black tracking-[-0.02em]"
          >
            {SITE_NAME_PARTS.lead} <i className="text-pennred">{SITE_NAME_PARTS.accent}</i>
          </Link>
          <p className="font-display text-sm italic">
            Forecasts for every grand prix, built on open data.
          </p>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-5 gap-y-1">
          {NAV_LINKS.map(({ to, label }) => (
            <Link key={to} to={to} className="text-[13px] hover:text-pennred">
              {label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="flex flex-col gap-1 border-t border-jet py-2 text-xs md:flex-row md:justify-between md:gap-8">
        <p>
          Data from{' '}
          <ExternalLink href="https://github.com/jolpica/jolpica-f1">Jolpica-F1</ExternalLink>,
          licence{' '}
          <ExternalLink href="https://creativecommons.org/licenses/by-nc-sa/4.0/">
            CC BY-NC-SA 4.0
          </ExternalLink>
          , and <ExternalLink href="https://openf1.org">OpenF1</ExternalLink>.
        </p>
        <ul aria-label="Author" className="flex gap-4">
          {authorLinks.map(({ label, href }) => (
            <li key={label}>
              <ExternalLink href={href}>{label}</ExternalLink>
            </li>
          ))}
          <li>
            <Link to="/about" className={LINK_CLASS}>
              About this site
            </Link>
          </li>
        </ul>
      </div>
      <p className="mb-6 bg-jet px-3 py-2 text-[11px] leading-snug text-paper">{DISCLAIMER}</p>
    </footer>
  )
}
