import { Outlet } from 'react-router'
import Footer from './Footer'
import IssueStrip from './IssueStrip'
import Masthead from './Masthead'
import ResultsTicker from './ResultsTicker'

const PAGE_WIDTH = 'mx-auto w-full max-w-[1180px] px-5 md:px-9'

export default function Layout() {
  return (
    <div className="flex min-h-screen flex-col">
      <div className={PAGE_WIDTH}>
        <Masthead />
        <IssueStrip />
      </div>
      <ResultsTicker />
      <main className={`${PAGE_WIDTH} flex-1 py-8`}>
        <Outlet />
      </main>
      <div className={PAGE_WIDTH}>
        <Footer />
      </div>
    </div>
  )
}
