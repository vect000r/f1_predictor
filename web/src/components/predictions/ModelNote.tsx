import type { ModelInfo } from '../../api/types'
import { formatDate } from '../../lib/format'
import Kicker from '../editorial/Kicker'

interface ModelNoteProps {
  model: ModelInfo
  inSample: boolean
}

export default function ModelNote({ model, inSample }: ModelNoteProps) {
  return (
    <aside aria-label="The model" className="space-y-2 border-y border-jet py-4">
      <Kicker>The model</Kicker>
      <p>
        Built on {formatDate(model.created_at, { timeZone: 'UTC' })} from results up to round{' '}
        {model.data_cutoff_round} of {model.data_cutoff_season}. The probabilities come from
        thousands of simulated races.
      </p>
      {inSample && (
        <p className="font-semibold text-pennred">
          The model learned from this race's result, so this comparison flatters it.
        </p>
      )}
    </aside>
  )
}
