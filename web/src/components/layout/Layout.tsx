import { Link, NavLink, Outlet } from 'react-router'
import { SITE_NAME } from '../../lib/site'
import Footer from './Footer'

const NAV_LINKS = [
  { to: '/schedule', label: 'Schedule' },
  { to: '/standings', label: 'Standings' },
  { to: '/drivers', label: 'Drivers' },
  { to: '/predictions', label: 'Predictions' },
  { to: '/about', label: 'About' },
]

function navLinkClassName({ isActive }: { isActive: boolean }) {
  return isActive
    ? 'font-bold text-white underline decoration-caramel decoration-2 underline-offset-4'
    : 'text-silver hover:text-white'
}

export default function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="bg-jet text-white">
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
          <Link to="/" className="text-xl font-bold">
            {SITE_NAME}
          </Link>
          <nav aria-label="Main" className="flex flex-wrap gap-x-4 gap-y-2">
            {NAV_LINKS.map(({ to, label }) => (
              <NavLink key={to} to={to} className={navLinkClassName}>
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 p-4">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
