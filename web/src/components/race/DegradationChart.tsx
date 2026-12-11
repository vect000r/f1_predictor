import { useState } from "react";
import {
  CartesianGrid,
  Line,
  LabelList,
  LineChart,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from "recharts";
import type { DriverPace } from "../../api/types";
import { chartLineStyle } from "../../lib/colors";
import { usePrefersReducedMotion } from "../../lib/motion";
import {
  compoundsIn,
  defaultDegradationIds,
  driverLabel,
  driverName,
  formatCompound,
  formatLapTime,
  formatSlope,
  MAX_DEGRADATION_DRIVERS,
  toStintLines,
} from "../../lib/paceData";

const CHART_HEIGHT = 320;
const CHART_MARGIN = { top: 12, right: 64, bottom: 4, left: 0 };
const TICK_STYLE = { fill: "var(--color-jet)", fontSize: 12 };
const COMPOUND_DASHES: (string | undefined)[] = [
  undefined,
  "6 4",
  "2 3",
  "10 3 2 3",
];
const LABEL_STYLE = { fill: "var(--color-jet)", fontSize: 11 };
const Y_PADDING_MS = 200;
const CHART_LABEL = "Lap time by tyre age";

function dashFor(compounds: string[], compound: string): string | undefined {
  return COMPOUND_DASHES[compounds.indexOf(compound) % COMPOUND_DASHES.length];
}

export default function DegradationChart({
  drivers,
}: {
  drivers: DriverPace[];
}) {
  const reducedMotion = usePrefersReducedMotion();
  const candidates = drivers.filter((driver) => driver.stints.length > 0);
  const [chosen, setChosen] = useState<string[] | null>(null);
  const selected = chosen ?? defaultDegradationIds(drivers);

  if (candidates.length === 0) return null;

  const lines = toStintLines(drivers, selected);
  const compounds = compoundsIn(lines);
  const colourOf = (id: string) => chartLineStyle(selected.indexOf(id) % 4);

  function toggle(id: string) {
    setChosen(
      selected.includes(id)
        ? selected.filter((item) => item !== id)
        : [...selected, id],
    );
  }

  return (
    <section className="space-y-2">
      <h3 className="font-display text-lg font-bold">Tyre degradation</h3>
      <p>
        Each line is one stint. A steeper climb means the tyres lose more time
        per lap; fuel burn is not separated out.
      </p>
      <div
        role="group"
        aria-label="Drivers shown"
        className="flex flex-wrap gap-2"
      >
        {candidates.map((driver) => {
          const pressed = selected.includes(driver.driver.id);
          return (
            <button
              key={driver.driver.id}
              type="button"
              aria-pressed={pressed}
              disabled={!pressed && selected.length >= MAX_DEGRADATION_DRIVERS}
              title={driverName(driver)}
              onClick={() => toggle(driver.driver.id)}
              className="border border-jet px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] disabled:cursor-not-allowed aria-pressed:bg-jet aria-pressed:text-paper"
            >
              {driverLabel(driver)}
            </button>
          );
        })}
      </div>
      <div role="img" aria-label={CHART_LABEL} className="w-full tabular-nums">
        <ResponsiveContainer width="100%" height={CHART_HEIGHT}>
          <LineChart margin={CHART_MARGIN}>
            <CartesianGrid
              stroke="var(--color-silver)"
              strokeWidth={0.5}
              vertical={false}
            />
            <XAxis
              type="number"
              dataKey="age"
              allowDecimals={false}
              domain={["dataMin", "dataMax"]}
              tick={TICK_STYLE}
              stroke="var(--color-jet)"
            />
            <YAxis
              type="number"
              dataKey="ms"
              domain={[
                (min: number) => min - Y_PADDING_MS,
                (max: number) => max + Y_PADDING_MS,
              ]}
              tick={TICK_STYLE}
              stroke="var(--color-jet)"
              tickFormatter={formatLapTime}
              width={44}
            />
            {lines.map((line) => (
              <Line
                key={line.key}
                data={line.points}
                dataKey="ms"
                type="linear"
                stroke={colourOf(line.driverId).color}
                strokeWidth={colourOf(line.driverId).width}
                strokeDasharray={dashFor(compounds, line.compound)}
                dot={false}
                isAnimationActive={!reducedMotion}
              >
                <LabelList
                  dataKey="label"
                  position="right"
                  style={LABEL_STYLE}
                />
              </Line>
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs">Lap time in seconds against tyre age in laps.</p>
      <ul
        aria-label="Compound legend"
        className="flex flex-wrap gap-x-4 gap-y-1 text-xs"
      >
        {compounds.map((compound) => (
          <li key={compound} className="flex items-center gap-1.5">
            <svg aria-hidden="true" width="24" height="4">
              <line
                x1="0"
                y1="2"
                x2="24"
                y2="2"
                stroke="var(--color-jet)"
                strokeWidth={2}
                strokeDasharray={dashFor(compounds, compound)}
              />
            </svg>
            <span>{formatCompound(compound)}</span>
          </li>
        ))}
      </ul>
      <div className="sr-only">
        <table>
          <caption>{CHART_LABEL}</caption>
          <thead>
            <tr>
              <th scope="col">Driver</th>
              <th scope="col">Compound</th>
              <th scope="col">Tyre age, laps</th>
              <th scope="col">Degradation, s per lap</th>
            </tr>
          </thead>
          <tbody>
            {drivers
              .filter((driver) => selected.includes(driver.driver.id))
              .flatMap((driver) =>
                driver.stints.map((stint, index) => (
                  <tr key={`${driver.driver.id}-${index}`}>
                    <th scope="row">{driverName(driver)}</th>
                    <td>{formatCompound(stint.compound)}</td>
                    <td>
                      {stint.tyre_age_start} to {stint.tyre_age_end}
                    </td>
                    <td>{formatSlope(stint.slope_ms_per_lap)}</td>
                  </tr>
                )),
              )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
