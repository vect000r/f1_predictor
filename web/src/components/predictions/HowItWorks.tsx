import type { ReactNode } from 'react'
import SectionTitle from '../editorial/SectionTitle'

function Step({ number, children }: { number: number; children: ReactNode }) {
  return (
    <li className="flex gap-4 border-t border-dotted border-jet/40 pt-4">
      <span
        aria-hidden="true"
        className="w-8 shrink-0 font-display text-[44px] font-black leading-none text-pennred"
      >
        {number}
      </span>
      <div className="space-y-2">{children}</div>
    </li>
  )
}

export default function HowItWorks({ usesModel = false }: { usesModel?: boolean }) {
  return (
    <section aria-label="How it works and limits" className="space-y-3">
      <SectionTitle>How it works and limits</SectionTitle>
      <ol className="space-y-4">
        <Step number={1}>
          {usesModel ? (
            <p>
              A machine-learning model learns from past results and simulates each race many times.
              The share of simulations in which something happens is the percentage you see.
            </p>
          ) : (
            <p>
              The machine-learning model is not available for this view, so these predictions are
              simple statistical baselines. They only look at results already stored for the current
              regulation era, so the amount of data is small.
            </p>
          )}
        </Step>
        <Step number={2}>
          <p>
            {usesModel
              ? 'The percentages are calibrated against past races. They are estimates, not certainties.'
              : 'No percentages are shown without the model. Each prediction shows how far off the same method has been in past races.'}
          </p>
        </Step>
        <Step number={3}>
          <p>
            Race check: past races are predicted again using only the data that existed before each
            race, then compared with what happened. Championship check: only complete seasons are
            used, at several points in the season against the final standings, so nothing is shown
            until a complete season exists.
          </p>
          <p>
            The championship check uses the final calendar, so it already knows about races that
            were cancelled later. Exact ties in final points are ordered by driver ID, not by the
            official countback.
          </p>
        </Step>
      </ol>
    </section>
  )
}
