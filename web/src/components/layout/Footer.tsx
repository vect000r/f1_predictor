import { Link } from 'react-router'
import { DISCLAIMER } from '../../lib/site'

const LINK_CLASS = 'underline hover:text-pennred'

export default function Footer() {
  return (
    <footer className="border-t-[3px] border-double border-jet pt-4 pb-10 text-xs">
      <div className="space-y-2">
        <p>
          Data from{' '}
          <a
            href="https://github.com/jolpica/jolpica-f1"
            rel="noreferrer"
            className={LINK_CLASS}
          >
            Jolpica-F1
          </a>
          , licensed{' '}
          <a
            href="https://creativecommons.org/licenses/by-nc-sa/4.0/"
            rel="noreferrer"
            className={LINK_CLASS}
          >
            CC BY-NC-SA 4.0
          </a>
          , and{' '}
          <a href="https://openf1.org" rel="noreferrer" className={LINK_CLASS}>
            OpenF1
          </a>
          .
        </p>
        <p>{DISCLAIMER}</p>
        <p>
          <Link to="/about" className={LINK_CLASS}>
            About this site
          </Link>
        </p>
      </div>
    </footer>
  )
}
