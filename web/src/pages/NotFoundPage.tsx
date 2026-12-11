import { Link } from 'react-router'
import Kicker from '../components/editorial/Kicker'

export default function NotFoundPage() {
  return (
    <div className="space-y-4 border-b-[3px] border-double border-jet pb-8">
      <Kicker>Error 404</Kicker>
      <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
        Page <em className="text-jasper">not found</em>
      </h1>
      <Link to="/" className="inline-block font-semibold underline hover:text-pennred">
        Back to the home page
      </Link>
    </div>
  )
}
