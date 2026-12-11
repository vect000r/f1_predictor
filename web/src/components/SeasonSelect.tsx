import { useId } from 'react'
import { useSeasons } from '../api/queries'

interface SeasonSelectProps {
  value: number | undefined
  onChange: (year: number) => void
}

export default function SeasonSelect({ value, onChange }: SeasonSelectProps) {
  const seasons = useSeasons()
  const selectId = useId()
  return (
    <div className="flex items-center gap-2">
      <label htmlFor={selectId} className="text-[11px] font-semibold uppercase tracking-[0.2em]">
        Season
      </label>
      <select
        id={selectId}
        value={value ?? ''}
        disabled={!seasons.data}
        onChange={(event) => onChange(Number(event.target.value))}
        className="border-b-2 border-jet bg-paper p-1 font-semibold text-jet"
      >
        {seasons.data?.seasons.map(({ year }) => (
          <option key={year} value={year}>
            {year}
          </option>
        ))}
      </select>
    </div>
  )
}
