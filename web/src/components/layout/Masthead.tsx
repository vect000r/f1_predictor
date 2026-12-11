import { Link, NavLink } from 'react-router'
import { SITE_NAME_PARTS } from '../../lib/site'

const NAV_LINKS = [
  { to: '/', label: 'Overview' },
  { to: '/schedule', label: 'Schedule' },
  { to: '/standings', label: 'Standings' },
  { to: '/drivers', label: 'Drivers' },
  { to: '/predictions', label: 'Predictions' },
  { to: '/about', label: 'About' },
]

function navLinkClassName({ isActive }: { isActive: boolean }) {
  const emphasis = isActive
    ? 'border-caramel font-semibold'
    : 'border-transparent font-medium hover:border-silver'
  return `border-b-2 text-[13px] ${emphasis}`
}

export default function Masthead() {
  return (
    <header className="flex flex-col gap-3 border-b-[3px] border-double border-jet pt-[22px] pb-3.5 sm:flex-row sm:items-baseline sm:justify-between sm:gap-8">
      <Link to="/" className="font-display text-[34px] font-black tracking-[-0.02em]">
        {SITE_NAME_PARTS.lead} <i className="text-pennred">{SITE_NAME_PARTS.accent}</i>
      </Link>
      <nav aria-label="Main" className="flex flex-wrap gap-x-[22px] gap-y-2">
        {NAV_LINKS.map(({ to, label }) => (
          <NavLink key={to} to={to} end={to === '/'} className={navLinkClassName}>
            {label}
          </NavLink>
        ))}
      </nav>
    </header>
  )
}
