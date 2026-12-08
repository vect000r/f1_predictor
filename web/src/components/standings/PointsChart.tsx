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
import type { DriverStandingRow } from '../../api/types'
import { lineStyles, pickTopDrivers, toChartRows } from '../../lib/chartData'
import Empty from '../states/Empty'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'

const TOP_DRIVER_COUNT = 10
const CHART_HEIGHT = 360
const CHART_LABEL = 'Cumulative points by round'

interface PointsChartProps {
  season: number
  standings: DriverStandingRow[]
}

export default function PointsChart({ season, standings }: PointsChartProps) {
  const [showAll, setShowAll] = useState(false)
  const { data: history, error, isPending } = useStandingsHistory(season)

  if (isPending) return <Loading />
  if (error) return <ErrorMessage />
  if (history.drivers.length === 0) return <Empty message="No points history yet." />

  const drivers = showAll ? history.drivers : pickTopDrivers(history, TOP_DRIVER_COUNT)
  const constructorsByDriver = Object.fromEntries(
    standings.map(({ driver, constructor }) => [driver.id, constructor]),
  )
  const styles = lineStyles(drivers, constructorsByDriver)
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
        <h2 className="text-xl font-bold">Points by round</h2>
        {history.drivers.length > TOP_DRIVER_COUNT && (
          <button
            type="button"
            aria-pressed={showAll}
            onClick={() => setShowAll(!showAll)}
            className="border border-jet px-3 py-1 text-jet"
          >
            Show all drivers
          </button>
        )}
      </div>
      <div role="img" aria-label={CHART_LABEL} className="w-full">
        <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
          <LineChart data={toChartRows(history)}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="round" />
            <YAxis />
            <Tooltip formatter={(value, id) => [value, fullNames[String(id)]]} />
            <Legend formatter={(id) => names[String(id)]} />
            {drivers.map(({ driver }) => (
              <Line
                key={driver.id}
                dataKey={driver.id}
                name={driver.id}
                type="monotone"
                stroke={styles[driver.id].color}
                strokeDasharray={styles[driver.id].dashArray}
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
