import type { ReactNode } from 'react'
import Kicker from '../components/editorial/Kicker'
import Lede from '../components/editorial/Lede'
import SectionTitle from '../components/editorial/SectionTitle'
import { DISCLAIMER, SITE_NAME } from '../lib/site'

const PROJECTION_CAVEAT =
  'A driver who is missing from a completed race counts as 0 points for that race, so the ' +
  'average of a mid-season replacement driver is diluted and a driver who has left is still ' +
  'projected for the remaining races.'
const REPOSITORY_URL = 'https://github.com/vect000r/f1_predictor'
const LINK_CLASS = 'underline hover:text-pennred'

interface ExternalLinkProps {
  href: string
  children: ReactNode
}

function ExternalLink({ href, children }: ExternalLinkProps) {
  return (
    <a href={href} rel="noreferrer" className={LINK_CLASS}>
      {children}
    </a>
  )
}

interface SectionProps {
  title: string
  children: ReactNode
}

function Section({ title, children }: SectionProps) {
  return (
    <section className="space-y-3 border-t border-jet pt-6">
      <SectionTitle>{title}</SectionTitle>
      {children}
    </section>
  )
}

export default function AboutPage() {
  return (
    <div className="max-w-[65ch] space-y-6">
      <header className="space-y-3 border-b-[3px] border-double border-jet pb-6">
        <Kicker>About</Kicker>
        <h1 className="text-[44px] font-black leading-[0.95] tracking-[-0.03em] md:text-[76px]">
          About {SITE_NAME}
        </h1>
        <Lede>{DISCLAIMER}</Lede>
      </header>
      <p>
        {SITE_NAME} is a fan and portfolio project. It is not a commercial service: it shows the
        schedule, results and standings of the Formula 1 seasons from the 2026 regulations onward,
        together with two simple predictions.
      </p>

      <Section title="Data sources">
        <p>
          Results, schedules and standings come from{' '}
          <ExternalLink href="https://github.com/jolpica/jolpica-f1">Jolpica-F1</ExternalLink>,
          licensed{' '}
          <ExternalLink href="https://creativecommons.org/licenses/by-nc-sa/4.0/">
            CC BY-NC-SA 4.0
          </ExternalLink>
          . <ExternalLink href="https://openf1.org">OpenF1</ExternalLink> is used as a fallback;
          its data is for non-commercial use.
        </p>
        <p>
          The code is released under the MIT licence. Data files in the repository are under CC
          BY-NC-SA 4.0. The source is on{' '}
          <ExternalLink href={REPOSITORY_URL}>GitHub</ExternalLink>.
        </p>
      </Section>

      <Section title="When the data refreshes">
        <p>
          The calendar is checked daily during the season and weekly in the off-season. Results
          are checked every hour around each session, mainly about one hour and three hours after
          it ends and again the next morning. Recent rounds are re-checked daily for a week to
          pick up corrections such as penalties, and the whole season is re-synced weekly.
        </p>
      </Section>

      <Section title="How the predictions work">
        <h3 className="text-lg font-bold">Race results</h3>
        <p>
          Once qualifying is done, the predicted finishing order is the qualifying order. Before
          that, drivers are ordered by their average finishing position over their most recent
          completed races. Ties go to the driver who is better placed in the championship, then to
          the driver id, and drivers without a result yet come last.
        </p>
        <p>
          The error is measured on past races: each race is predicted using only the data from
          before it, plus its own qualifying when the prediction is based on qualifying, and then
          compared with the actual result.
        </p>
        <h3 className="text-lg font-bold">Championship</h3>
        <p>
          Projected points are a driver&apos;s current points, plus the remaining races times
          their average points per completed race, plus the remaining sprints times their average
          points per completed sprint. Projected positions rank by projected points, then by
          current points.
        </p>
        <p>{PROJECTION_CAVEAT}</p>
        <p>
          The error is measured only on complete seasons: at several points during such a season
          the projection is compared with the final standings. Until a complete season exists, no
          championship error is shown, and the Predictions page says so.
        </p>
        <h3 className="text-lg font-bold">How accurate they are</h3>
        <p>
          The Predictions page shows the measured errors. No confidence scores are shown, because
          a made-up percentage would mislead. Only data from that regulations era onward is used,
          so the dataset is small and the errors can be large.
        </p>
      </Section>
    </div>
  )
}
