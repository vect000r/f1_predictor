import type { ReactNode } from 'react'
import { Link } from 'react-router'

export interface RankedItem {
  key: string
  rank: ReactNode
  label: ReactNode
  value?: ReactNode
  to?: string
}

const ROW_CLASS = 'flex items-baseline gap-3.5 py-2'

function RowContent({ rank, label, value }: RankedItem) {
  return (
    <>
      <span className="w-7 shrink-0 font-display text-xl font-black text-pennred">{rank}</span>
      <span>{label}</span>
      {value !== undefined && <span className="ml-auto font-semibold tabular-nums">{value}</span>}
    </>
  )
}

export default function RankedList({ items }: { items: RankedItem[] }) {
  return (
    <ol>
      {items.map((item) => (
        <li key={item.key} className="border-b border-dotted border-jet/40">
          {item.to === undefined ? (
            <div className={ROW_CLASS}>
              <RowContent {...item} />
            </div>
          ) : (
            <Link to={item.to} className={`${ROW_CLASS} hover:text-pennred`}>
              <RowContent {...item} />
            </Link>
          )}
        </li>
      ))}
    </ol>
  )
}
