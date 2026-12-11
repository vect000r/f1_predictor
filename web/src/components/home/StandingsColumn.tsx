import { Link } from 'react-router'
import RankedList, { type RankedItem } from '../editorial/RankedList'
import SectionTitle from '../editorial/SectionTitle'
import Empty from '../states/Empty'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

const NO_STANDINGS_TEXT = 'No standings yet.'

interface StandingsColumnProps {
  title: string
  isLoading: boolean
  isError: boolean
  items: RankedItem[]
}

export default function StandingsColumn({ title, isLoading, isError, items }: StandingsColumnProps) {
  const body = () => {
    if (isLoading) return <Loading />
    if (isError) return <ErrorMessage />
    if (items.length === 0) return <Empty message={NO_STANDINGS_TEXT} />
    return <RankedList items={items} />
  }
  return (
    <section aria-label={`${title} standings`} className="space-y-3">
      <SectionTitle>{title}</SectionTitle>
      {body()}
      <Link to="/standings" className="inline-block text-[13px] underline hover:text-pennred">
        Full standings
      </Link>
    </section>
  )
}
