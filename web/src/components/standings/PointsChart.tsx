import { useState } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useStandingsHistory } from '../../api/queries'
import { pickTopDrivers, toChartRows } from '../../lib/chartData'
import { chartLineStyle } from '../../lib/colors'
import SectionTitle from '../editorial/SectionTitle'
import Empty from '../states/Empty'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

const TOP_DRIVER_COUNT = 10
const CHART_HEIGHT = 360
const CHART_LABEL = 'Cumulative points by round'
const TICK_STYLE = { fill: 'var(--color-jet)', fontSize: 12 }
const TOOLTIP_STYLE = { background: 'var(--color-paper)', border: '1px solid var(--color-jet)' }
const TEXT_STYLE = { color: 'var(--color-jet)' }

interface PointsChartProps {
  season: number
}

export default function PointsChart({ season }: PointsChartProps) {
  const [showAll, setShowAll] = useState(false)
  const { data: history, error, isPending } = useStandingsHistory(season)

  if (isPending) return <Loading />
  if (error) return <ErrorMessage />
  if (history.drivers.length === 0) return <Empty message="No points history yet." />

  const ranked = pickTopDrivers(history, history.drivers.length)
  const drivers = showAll ? ranked : ranked.slice(0, TOP_DRIVER_COUNT)
  const names = Object.fromEntries(
    history.drivers.map(({ driver }) => [
      driver.id,
      driver.code ?? `${driver.given_name} ${driver.family_name}`,
    ]),
  )
  const fullNames = Object.fromEntries(
    history.drivers.map(({ driver }) => [driver.id, `${driver.given_name} ${driver.family_name}`]),
  )

  return (
    <section className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <SectionTitle>Points by round</SectionTitle>
        {history.drivers.length > TOP_DRIVER_COUNT && (
          <button
            type="button"
            aria-pressed={showAll}
            onClick={() => setShowAll(!showAll)}
            className="border border-jet px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] aria-pressed:bg-jet aria-pressed:text-paper"
          >
            Show all drivers
          </button>
        )}
      </div>
      <div role="img" aria-label={CHART_LABEL} className="w-full tabular-nums">
        <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
          <LineChart data={toChartRows(history)}>
            <CartesianGrid stroke="var(--color-silver)" strokeWidth={0.5} vertical={false} />
            <XAxis dataKey="round" tick={TICK_STYLE} stroke="var(--color-jet)" />
            <YAxis tick={TICK_STYLE} stroke="var(--color-jet)" />
            <Tooltip
              contentStyle={TOOLTIP_STYLE}
              itemStyle={TEXT_STYLE}
              formatter={(value, id) => [value, fullNames[String(id)]]}
            />
            <Legend
              itemSorter={null}
              formatter={(id) => <span style={TEXT_STYLE}>{names[String(id)]}</span>}
            />
            {drivers.map(({ driver }, rank) => (
              <Line
                key={driver.id}
                dataKey={driver.id}
                name={driver.id}
                type="monotone"
                stroke={chartLineStyle(rank).color}
                strokeWidth={chartLineStyle(rank).width}
                strokeDasharray={chartLineStyle(rank).dashArray}
                connectNulls={false}
                dot={false}
              />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
