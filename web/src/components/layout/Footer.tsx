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

const BAND_LINK_CLASS = 'underline hover:text-silver'

function ExternalLink({ href, children }: { href: string; children: string }) {
  return (
    <a href={href} rel="noreferrer" target="_blank" className={BAND_LINK_CLASS}>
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
    <footer className="border-t-[3px] border-double border-jet pb-10">
      <div className="flex flex-col gap-3 py-3.5 sm:flex-row sm:items-baseline sm:justify-between sm:gap-8">
        <Link to="/" className="font-display text-[34px] font-black tracking-[-0.02em]">
          {SITE_NAME_PARTS.lead} <i className="text-pennred">{SITE_NAME_PARTS.accent}</i>
        </Link>
        <nav aria-label="Footer" className="flex flex-wrap gap-x-[22px] gap-y-2">
          {NAV_LINKS.map(({ to, label }) => (
            <Link key={to} to={to} className="text-[13px] hover:text-pennred">
              {label}
            </Link>
          ))}
        </nav>
      </div>
      <div className="flex flex-col gap-3 bg-jet px-4 py-4 text-[13px] text-paper sm:flex-row sm:justify-between sm:gap-8">
        <p>
          Data from{' '}
          <ExternalLink href="https://github.com/jolpica/jolpica-f1">Jolpica-F1</ExternalLink>,
          licensed{' '}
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
        </ul>
      </div>
      <div className="space-y-2 pt-3 text-xs">
        <p>{DISCLAIMER}</p>
        <p>
          <Link to="/about" className="underline hover:text-pennred">
            About this site
          </Link>
        </p>
      </div>
    </footer>
  )
}
