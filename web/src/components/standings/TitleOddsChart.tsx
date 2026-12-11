import { useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useChampionshipPrediction, useTitleHistory } from "../../api/queries";
import type { ChampionshipPredictionResponse } from "../../api/types";
import { formatRoundTick } from "../../lib/chartData";
import { chartLineStyle } from "../../lib/colors";
import { usePrefersReducedMotion } from "../../lib/motion";
import { formatProbability } from "../../lib/predictionViz";
import {
  hasTitleOdds,
  LABELLED_LINE_COUNT,
  rankByLatestOdds,
  TABLE_COLUMN_COUNT,
  toTitleRows,
  type TitleKind,
} from "../../lib/titleOdds";
import SectionTitle from "../editorial/SectionTitle";
import ChartTooltip from "./ChartTooltip";

const PLOT_HEIGHT = 320;
const TOOLTIP_BAND_HEIGHT = 168;
const CHART_HEIGHT = PLOT_HEIGHT + TOOLTIP_BAND_HEIGHT;
const CHART_MARGIN = {
  top: TOOLTIP_BAND_HEIGHT,
  right: 12,
  bottom: 0,
  left: -12,
};
const TOOLTIP_POSITION = { x: 0, y: 0 };
const TOOLTIP_WRAPPER_STYLE = { width: "100%", maxWidth: 460 };
const MIN_TICK_GAP = 12;
const TICK_STYLE = { fill: "var(--color-jet)", fontSize: 12 };
const PERCENT = 100;
const PROBABILITY_DOMAIN: [number, number] = [0, 1];
const KINDS: { kind: TitleKind; label: string }[] = [
  { kind: "drivers", label: "Drivers" },
  { kind: "constructors", label: "Constructors" },
];

function namesFor(
  championship: ChampionshipPredictionResponse | undefined,
  kind: TitleKind,
  full: boolean,
): Record<string, string> {
  if (!championship) return {};
  if (kind === "constructors") {
    return Object.fromEntries(
      (championship.constructors ?? []).map(({ constructor }) => [
        constructor.id,
        constructor.name,
      ]),
    );
  }
  return Object.fromEntries(
    championship.entries.map(({ driver }) => [
      driver.id,
      full || !driver.code
        ? `${driver.given_name} ${driver.family_name}`
        : driver.code,
    ]),
  );
}

function tickPercent(value: number): string {
  return `${Math.round(value * PERCENT)}%`;
}

export default function TitleOddsChart({ season }: { season: number }) {
  const [kind, setKind] = useState<TitleKind>("drivers");
  const reducedMotion = usePrefersReducedMotion();
  const history = useTitleHistory(season);
  const championship = useChampionshipPrediction(season).data;
  const rounds = history.data?.rounds ?? [];

  if (history.data?.state !== "available" || !hasTitleOdds(rounds, "drivers"))
    return null;

  const ranked = rankByLatestOdds(rounds, kind);
  const rows = toTitleRows(rounds, kind, ranked);
  const legendNames = namesFor(championship, kind, false);
  const fullNames = namesFor(championship, kind, true);
  const nameOf = (id: string, names: Record<string, string>) => names[id] ?? id;
  const tableIds = ranked.slice(0, TABLE_COLUMN_COUNT);
  const label = `${kind === "drivers" ? "Driver" : "Constructor"} title probability by round`;

  return (
    <section className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <SectionTitle>Title chances by round</SectionTitle>
        <div role="group" aria-label="Title chances for" className="flex gap-2">
          {KINDS.filter((option) => hasTitleOdds(rounds, option.kind)).map(
            (option) => (
              <button
                key={option.kind}
                type="button"
                aria-pressed={kind === option.kind}
                onClick={() => setKind(option.kind)}
                className="border border-jet px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] aria-pressed:bg-jet aria-pressed:text-paper"
              >
                {option.label}
              </button>
            ),
          )}
        </div>
      </div>
      <p>The model&apos;s title probability after each round.</p>
      <div role="img" aria-label={label} className="w-full tabular-nums">
        <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
          <LineChart data={rows} margin={CHART_MARGIN}>
            <CartesianGrid
              stroke="var(--color-silver)"
              strokeWidth={0.5}
              vertical={false}
            />
            <XAxis
              dataKey="round"
              tick={TICK_STYLE}
              stroke="var(--color-jet)"
              tickFormatter={formatRoundTick}
              interval="preserveStartEnd"
              minTickGap={MIN_TICK_GAP}
            />
            <YAxis
              domain={PROBABILITY_DOMAIN}
              tick={TICK_STYLE}
              stroke="var(--color-jet)"
              tickFormatter={tickPercent}
            />
            <Tooltip
              defaultIndex={rows.length - 1}
              allowEscapeViewBox={{ x: false, y: false }}
              position={TOOLTIP_POSITION}
              wrapperStyle={TOOLTIP_WRAPPER_STYLE}
              isAnimationActive={false}
              content={({ active, payload, label: round }) => (
                <ChartTooltip
                  active={active}
                  values={(payload ?? [])
                    .filter(
                      ({ value }) => value !== null && value !== undefined,
                    )
                    .map(({ dataKey, value }) => ({
                      id: String(dataKey),
                      points: Number(value),
                    }))}
                  round={Number(round)}
                  names={Object.fromEntries(
                    ranked.map((id) => [id, nameOf(id, fullNames)]),
                  )}
                  format={formatProbability}
                />
              )}
            />
            {[...ranked].reverse().map((id) => {
              const style = chartLineStyle(ranked.indexOf(id));
              return (
                <Line
                  key={id}
                  dataKey={id}
                  name={id}
                  type="monotone"
                  stroke={style.color}
                  strokeWidth={style.width}
                  strokeDasharray={style.dashArray}
                  connectNulls={false}
                  dot={false}
                  isAnimationActive={!reducedMotion}
                />
              );
            })}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <ul
        aria-label="Chart legend"
        className="flex flex-wrap gap-x-4 gap-y-1 text-xs"
      >
        {ranked.slice(0, LABELLED_LINE_COUNT).map((id, rank) => (
          <li key={id} className="flex items-center gap-1.5">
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
            <span>{nameOf(id, legendNames)}</span>
          </li>
        ))}
      </ul>
      <div className="sr-only">
        <table>
          <caption>{label}</caption>
          <thead>
            <tr>
              <th scope="col">Round</th>
              {tableIds.map((id) => (
                <th key={id} scope="col">
                  {nameOf(id, fullNames)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={String(row.round)}>
                <th scope="row">{row.round}</th>
                {tableIds.map((id) => (
                  <td key={id}>
                    {row[id] === null
                      ? "-"
                      : formatProbability(Number(row[id]))}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
