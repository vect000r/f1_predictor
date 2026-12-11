import { useState } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useStandingsHistory } from '../../api/queries'
import { formatRoundTick, pickTopDrivers, toChartRows } from '../../lib/chartData'
import { chartLineStyle } from '../../lib/colors'
import SectionTitle from '../editorial/SectionTitle'
import Empty from '../states/Empty'
import ErrorMessage from '../states/ErrorMessage'
import Loading from '../states/Loading'
import ChartTooltip from './ChartTooltip'

const TOP_DRIVER_COUNT = 10
const PLOT_HEIGHT = 360
const TOOLTIP_BAND_HEIGHT = 168
const CHART_HEIGHT = PLOT_HEIGHT + TOOLTIP_BAND_HEIGHT
const CHART_MARGIN = { top: TOOLTIP_BAND_HEIGHT, right: 12, bottom: 0, left: -12 }
const TOOLTIP_POSITION = { x: 0, y: 0 }
const TOOLTIP_WRAPPER_STYLE = { width: '100%', maxWidth: 460 }
const MIN_TICK_GAP = 12
const CHART_LABEL = 'Cumulative points by round'
const TICK_STYLE = { fill: 'var(--color-jet)', fontSize: 12 }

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
  const raceNames = Object.fromEntries(
    history.rounds.map(({ round, race_name }) => [round, race_name]),
  )
  const rows = toChartRows(history)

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
          <LineChart data={rows} margin={CHART_MARGIN}>
            <CartesianGrid stroke="var(--color-silver)" strokeWidth={0.5} vertical={false} />
            <XAxis
              dataKey="round"
              tick={TICK_STYLE}
              stroke="var(--color-jet)"
              tickFormatter={formatRoundTick}
              interval="preserveStartEnd"
              minTickGap={MIN_TICK_GAP}
            />
            <YAxis tick={TICK_STYLE} stroke="var(--color-jet)" />
            <Tooltip
              defaultIndex={rows.length - 1}
              allowEscapeViewBox={{ x: false, y: false }}
              position={TOOLTIP_POSITION}
              wrapperStyle={TOOLTIP_WRAPPER_STYLE}
              isAnimationActive={false}
              content={({ active, payload, label }) => (
                <ChartTooltip
                  active={active}
                  values={(payload ?? []).map(({ dataKey, value }) => ({
                    id: String(dataKey),
                    points: Number(value),
                  }))}
                  round={Number(label)}
                  raceName={raceNames[Number(label)]}
                  names={fullNames}
                />
              )}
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
      <ul aria-label="Chart legend" className="flex flex-wrap gap-x-4 gap-y-1 text-xs">
        {drivers.map(({ driver }, rank) => (
          <li key={driver.id} className="flex items-center gap-1.5">
            <svg aria-hidden="true" width="18" height="4">
              <line
                x1="0"
                y1="2"
                x2="18"
                y2="2"
                stroke={chartLineStyle(rank).color}
                strokeWidth={chartLineStyle(rank).width}
                strokeDasharray={chartLineStyle(rank).dashArray}
              />
            </svg>
            <span>{names[driver.id]}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
