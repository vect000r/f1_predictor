import { Fragment, useState } from 'react'
import {
  formatProbability,
  sortByProbability,
  type ProbabilityEntry,
  type ProbabilitySort,
} from '../../lib/predictionViz'
import EditorialTable from '../editorial/EditorialTable'
import SectionTitle from '../editorial/SectionTitle'
import ProbabilityBar from './ProbabilityBar'
import TeamMark from './TeamMark'

const SORTS: [ProbabilitySort, string][] = [
  ['expected', 'Expected position'],
  ['win', 'Win'],
  ['podium', 'Podium'],
]
const WIDE_ONLY = 'hidden md:table-cell'
const NAME_CELL =
  'w-44 !border-dotted !border-jet/40 !text-base !font-normal !normal-case !tracking-normal'
const COMPACT_COLUMNS =
  '[&_td]:!pr-1.5 [&_th]:!pr-1.5 [&_th]:!tracking-normal [&_td:last-child]:!pr-0 [&_th:last-child]:!pr-0 md:[&_td]:!pr-6 md:[&_th]:!pr-6'
const BUTTON_CLASS =
  'border border-jet px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] aria-pressed:bg-jet aria-pressed:text-paper'

function Row({ entry }: { entry: ProbabilityEntry }) {
  const [open, setOpen] = useState(false)
  const { driver, constructor, expected_position } = entry
  return (
    <Fragment>
      <tr>
        <td className="w-10 font-display text-3xl font-black text-pennred">{entry.predicted_position}</td>
        <th scope="row" className={NAME_CELL}>
          <span className="font-display text-lg font-bold">{driver.family_name}</span>
          {constructor && (
            <span className="flex items-center gap-1.5 text-[11px] uppercase">
              <TeamMark constructorId={constructor.id} />
              {constructor.name}
            </span>
          )}
          {entry.low_data && <span className="block text-xs italic">low data</span>}
          <button
            type="button"
            aria-expanded={open}
            aria-label={`More for ${driver.family_name}`}
            onClick={() => setOpen(!open)}
            className="text-xs underline md:hidden"
          >
            {open ? 'Less' : 'More'}
          </button>
        </th>
        <td>
          <ProbabilityBar probability={entry.p_win} accent />
        </td>
        <td>
          <ProbabilityBar probability={entry.p_podium} />
        </td>
        <td className={WIDE_ONLY}>
          <ProbabilityBar probability={entry.p_points} />
        </td>
        <td className={`${WIDE_ONLY} font-semibold`}>{formatProbability(entry.p_dnf)}</td>
        <td className={`${WIDE_ONLY} font-semibold`}>{expected_position.toFixed(1)}</td>
      </tr>
      {open && (
        <tr className="md:hidden">
          <td colSpan={4}>
            Points {formatProbability(entry.p_points)} · DNF {formatProbability(entry.p_dnf)} ·
            Expected position {expected_position.toFixed(1)}
          </td>
        </tr>
      )}
    </Fragment>
  )
}

export default function ProbabilityTable({ entries }: { entries: ProbabilityEntry[] }) {
  const [sort, setSort] = useState<ProbabilitySort>('expected')
  return (
    <section aria-label="Race probabilities" className="space-y-3">
      <SectionTitle>The chances</SectionTitle>
      <div role="group" aria-label="Sort by" className="flex flex-wrap gap-2">
        {SORTS.map(([value, label]) => (
          <button
            key={value}
            type="button"
            aria-pressed={sort === value}
            onClick={() => setSort(value)}
            className={BUTTON_CLASS}
          >
            {label}
          </button>
        ))}
      </div>
      <div className={COMPACT_COLUMNS}>
        <EditorialTable label="Race probabilities">
          <thead>
            <tr>
              <th scope="col" aria-label="Predicted position">
                Pred.
              </th>
              <th scope="col">Driver</th>
              <th scope="col">Win</th>
              <th scope="col">Podium</th>
              <th scope="col" className={WIDE_ONLY}>
                Points
              </th>
              <th scope="col" className={WIDE_ONLY}>
                DNF
              </th>
              <th scope="col" className={WIDE_ONLY} aria-label="Expected position">
                Exp.
              </th>
            </tr>
          </thead>
          <tbody>
            {sortByProbability(entries, sort).map((entry) => (
              <Row key={entry.driver.id} entry={entry} />
            ))}
          </tbody>
        </EditorialTable>
      </div>
    </section>
  )
}
