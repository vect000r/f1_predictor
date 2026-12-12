import { sessionLabel } from '../../lib/paceData'

interface SessionPickerProps {
  types: string[]
  value: string
  onChange: (type: string) => void
}

export default function SessionPicker({ types, value, onChange }: SessionPickerProps) {
  return (
    <div role="group" aria-label="Practice session" className="flex flex-wrap gap-2">
      {types.map((type) => (
        <button
          key={type}
          type="button"
          aria-pressed={type === value}
          onClick={() => onChange(type)}
          className="border border-jet px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.2em] aria-pressed:bg-jet aria-pressed:text-paper"
        >
          {sessionLabel(type)}
        </button>
      ))}
    </div>
  )
}
