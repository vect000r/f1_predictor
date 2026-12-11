import SectionTitle from '../editorial/SectionTitle'

export default function HowItWorks() {
  return (
    <section aria-label="How it works and limits" className="space-y-3">
      <SectionTitle>How it works and limits</SectionTitle>
      <p>
        Both predictions are simple baselines, not a machine-learning model. They only look at
        results already stored for the current regulation era, so the amount of data is small.
      </p>
      <p>
        There is no confidence score, because a made-up one would mislead. Instead each prediction
        shows how far off the same method has been in the past.
      </p>
      <p>
        Race check: past races are predicted again using only the data that existed before each
        race, then compared with what happened. Championship check: only complete seasons are used,
        at several points in the season against the final standings, so nothing is shown until a
        complete season exists.
      </p>
      <p>
        The championship check uses the final calendar, so it already knows about races that were
        cancelled later. Exact ties in final points are ordered by driver ID, not by the official
        countback.
      </p>
    </section>
  )
}
