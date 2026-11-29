import { Link } from 'react-router'

const DISCLAIMER =
  'This is an unofficial project and is not associated in any way with the Formula 1 companies. ' +
  'F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP, GRAND PRIX and related marks ' +
  'are trade marks of Formula One Licensing B.V.'
const LINK_CLASS = 'underline hover:text-pennred'

export default function Footer() {
  return (
    <footer className="border-t border-jet/20 text-sm">
      <div className="mx-auto w-full max-w-5xl space-y-2 p-4">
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
